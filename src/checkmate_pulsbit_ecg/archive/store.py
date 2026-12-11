"""Lokales Archiv: SQLite-Metadaten + unveränderliche Originaldateien (docs/07 §2, §5).

- Jede Aufnahme hat eine ``record_uuid`` (UUID v4). Fachlicher Schlüssel (Geräte-SN, recordName) erkennt Dubletten;
  SHA-256 der Originaldatei sichert die Integrität (gleicher Schlüssel + anderer Inhalt = Konflikt, nichts wird überschrieben).
- Die Gerätezuordnung (Benutzerbyte 0/1/2) bleibt unveränderlich gespeichert; jede Zuordnungsänderung landet mit
  Zeitstempel in ``assignment_history``.
- Bei jedem Öffnen wird die Datenbank gesichert; die Anzahl der Backups ist einstellbar.
- Alle Zugriffe auf Datenbank und Dateien laufen über diese Klasse bzw. ``BlobStore``. Dadurch kann später eine
  Verschlüsselung (z. B. SQLCipher, verschlüsselte Ablage mit Schlüssel im OS-Schlüsselbund) ergänzt werden,
  ohne die übrigen Schichten zu ändern.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import sqlite3
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from ..analysis.base import AnalysisResult
from ..device import formats
from ..device.session import DownloadResult

SCHEMA_VERSION = 3  # 2: Tabelle analysis (automatische Analyse); 3: Tabelle recording_note (Notizen, Symptome)
DEFAULT_BACKUP_KEEP = 10
DB_NAME = "archiv.sqlite"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS device (
    device_id   INTEGER PRIMARY KEY,
    serial      TEXT NOT NULL UNIQUE,
    model       TEXT,
    firmware    TEXT,
    device_type INTEGER,
    info_json   TEXT,
    first_seen  TEXT NOT NULL,
    last_seen   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS person (
    person_id    INTEGER PRIMARY KEY,
    display_name TEXT,               -- NULL = Standardname (z. B. „Benutzer A“) aus default_label
    default_label TEXT,              -- 'A' / 'B' bei automatisch angelegten Personen
    notes        TEXT,
    created_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS slot_person (   -- Zuordnung Geräte-Benutzerplatz -> Person für neue Importe
    device_id INTEGER NOT NULL REFERENCES device(device_id),
    slot      INTEGER NOT NULL,
    person_id INTEGER NOT NULL REFERENCES person(person_id),
    PRIMARY KEY (device_id, slot)
);
CREATE TABLE IF NOT EXISTS recording (
    record_uuid       TEXT PRIMARY KEY,
    device_id         INTEGER NOT NULL REFERENCES device(device_id),
    record_name       TEXT NOT NULL,
    recorded_at_local TEXT NOT NULL,     -- Geräte-Ortszeit, ISO ohne Zone
    host_tz           TEXT,              -- Zeitzone des Rechners beim Import, z. B. "CET +01:00"
    device_user_slot  INTEGER NOT NULL,  -- 0 Einzelbetrieb, 1 A, 2 B (unveränderlich)
    person_id         INTEGER REFERENCES person(person_id),
    measure_mode      INTEGER,
    diagnosis         INTEGER,
    hr INTEGER, qrs_ms INTEGER, qt_ms INTEGER, qtc_ms INTEGER, st_mv REAL, pvcs INTEGER,
    sample_rate_hz    INTEGER NOT NULL,
    n_samples         INTEGER NOT NULL,
    ecg_sha256        TEXT NOT NULL,
    dlc_raw           BLOB NOT NULL,
    transport         TEXT,
    imported_at       TEXT NOT NULL,
    UNIQUE (device_id, record_name)
);
CREATE INDEX IF NOT EXISTS ix_recording_time ON recording(recorded_at_local);
CREATE TABLE IF NOT EXISTS analysis (       -- Ergebnisse der Analyse-Engines (Hinweise, keine Diagnose)
    id            INTEGER PRIMARY KEY,
    record_uuid   TEXT NOT NULL REFERENCES recording(record_uuid),
    engine        TEXT NOT NULL,
    engine_version TEXT NOT NULL,
    params_hash   TEXT NOT NULL,       -- SHA-256 der Parameter (JSON, sortiert)
    input_sha256  TEXT NOT NULL,       -- SHA-256 der analysierten Originaldatei
    created_at    TEXT NOT NULL,
    result_json   TEXT NOT NULL,
    UNIQUE (record_uuid, engine, engine_version, params_hash)
);
CREATE INDEX IF NOT EXISTS ix_analysis_record ON analysis(record_uuid);
CREATE TABLE IF NOT EXISTS assignment_history (
    id            INTEGER PRIMARY KEY,
    record_uuid   TEXT NOT NULL REFERENCES recording(record_uuid),
    old_person_id INTEGER,
    new_person_id INTEGER,
    changed_at    TEXT NOT NULL,        -- UTC ISO
    source        TEXT NOT NULL,        -- 'device' | 'manual'
    note          TEXT
);
CREATE TABLE IF NOT EXISTS import_conflict (
    id          INTEGER PRIMARY KEY,
    record_uuid TEXT NOT NULL,
    new_sha256  TEXT NOT NULL,
    detected_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS recording_note (  -- Notiz und Symptom-Schlagworte des Nutzers je Aufnahme
    record_uuid TEXT PRIMARY KEY REFERENCES recording(record_uuid),
    text        TEXT NOT NULL DEFAULT '',
    tags        TEXT NOT NULL DEFAULT '[]', -- JSON-Liste fester Schlüssel (NOTE_TAGS)
    updated_at  TEXT NOT NULL            -- UTC ISO
);
"""

# Feste Schlagworte für Symptome und Situation (Schlüssel englisch, Texte in gui/texts.py)
NOTE_TAGS = ("palpitations", "racing_heart", "dizziness", "chest_pain", "shortness_of_breath", "at_rest",
             "after_exercise", "after_medication", "routine_check")


@dataclass(frozen=True)
class Note:
    text: str = ""
    tags: tuple[str, ...] = ()
    updated_at: str = ""

    def __bool__(self) -> bool:
        return bool(self.text.strip() or self.tags)

    def to_dict(self) -> dict:
        return {"text": self.text, "tags": list(self.tags), "updated_at": self.updated_at}


def _utcnow() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


def _host_tz() -> str:
    now = _dt.datetime.now().astimezone()
    off = now.strftime("%z")
    return f"{now.tzname()} {off[:3]}:{off[3:]}"


class BlobStore:
    """Unveränderliche Ablage der Originaldateien, adressiert über SHA-256."""

    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def _path(self, sha: str) -> Path:
        return self.root / sha[:2] / f"{sha}.bin"

    def put(self, data: bytes) -> str:
        sha = hashlib.sha256(data).hexdigest()
        p = self._path(sha)
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(p)
        return sha

    def get(self, sha: str) -> bytes:
        data = self._path(sha).read_bytes()
        if hashlib.sha256(data).hexdigest() != sha:
            raise IOError(f"Originaldatei {sha} ist beschädigt")
        return data


@dataclass
class ImportReport:
    device_id: int
    added: list[str] = field(default_factory=list)  # record_uuids
    duplicates: list[str] = field(default_factory=list)  # record_names
    conflicts: list[str] = field(default_factory=list)  # record_names
    errors: dict[str, str] = field(default_factory=dict)  # record_name -> Fehler
    warnings: dict[str, list[str]] = field(default_factory=dict)  # record_name -> Plausibilitätshinweise


@dataclass
class Person:
    person_id: int
    display_name: str | None
    default_label: str | None
    notes: str | None

    def label(self, fallback_fmt: str = "Benutzer {}") -> str:
        if self.display_name:
            return self.display_name
        return fallback_fmt.format(self.default_label or "?")


class Archive:
    def __init__(self, data_dir: Path, backup_keep: int | None = None, make_backup: bool = True):
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.dir / DB_NAME
        existed = self.db_path.exists()
        self.db = sqlite3.connect(self.db_path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self._check_version()
        if existed and make_backup:
            self.backup()  # vor jeder Schemaänderung
        self.db.executescript(_SCHEMA)
        self._init_meta()
        self.blobs = BlobStore(self.dir / "originals")
        if backup_keep is not None:
            self.set_setting("backup_keep", str(backup_keep))

    # ------------------------------------------------------------------ Einstellungen / Backup

    def _check_version(self) -> None:
        """Neueres Archiv nicht anfassen (auch nicht sichern oder migrieren)."""
        try:
            row = self.db.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
        except sqlite3.OperationalError:
            return  # neues Archiv
        if row and int(row[0]) > SCHEMA_VERSION:
            v = int(row[0])
            self.db.close()
            raise RuntimeError(f"Archiv hat Schema {v}, dieses Programm kennt nur bis {SCHEMA_VERSION}")

    def _init_meta(self) -> None:
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO meta VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))
            self.db.execute("INSERT OR IGNORE INTO meta VALUES ('backup_keep', ?)", (str(DEFAULT_BACKUP_KEEP),))
        v = int(self.setting("schema_version"))
        # Migrationen: v1 → v2 (Tabelle analysis) und v2 → v3 (Tabelle recording_note) legen nur Tabellen an
        # (geschieht über _SCHEMA), vorhandene Daten bleiben unverändert.
        if v < SCHEMA_VERSION:
            self.set_setting("schema_version", str(SCHEMA_VERSION))

    def setting(self, key: str, default: str | None = None) -> str | None:
        row = self.db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row[0] if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, value))

    @property
    def backup_dir(self) -> Path:
        return self.dir / "backups"

    def backup(self) -> Path | None:
        try:
            keep = int(self.setting("backup_keep", str(DEFAULT_BACKUP_KEEP)))
        except sqlite3.OperationalError:  # Datei ohne Tabelle meta
            keep = DEFAULT_BACKUP_KEEP
        if keep <= 0:
            return None
        self.backup_dir.mkdir(exist_ok=True)
        stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        target = self.backup_dir / f"archiv-{stamp}.sqlite"
        dst = sqlite3.connect(target)
        with dst:
            self.db.backup(dst)
        dst.close()
        backups = sorted(self.backup_dir.glob("archiv-*.sqlite"))
        for old in backups[: max(0, len(backups) - keep)]:
            old.unlink()
        return target

    def close(self) -> None:
        self.db.close()

    # ------------------------------------------------------------------ Geräte / Personen

    def upsert_device(self, serial: str, model=None, firmware=None, device_type=None, info: dict | None = None) -> int:
        now = _utcnow()
        with self.db:
            row = self.db.execute("SELECT device_id FROM device WHERE serial = ?", (serial,)).fetchone()
            if row:
                self.db.execute(
                    "UPDATE device SET model = COALESCE(?, model), firmware = COALESCE(?, firmware),"
                    " device_type = COALESCE(?, device_type), info_json = COALESCE(?, info_json), last_seen = ?"
                    " WHERE device_id = ?",
                    (model, firmware, device_type, json.dumps(info) if info else None, now, row[0]),
                )
                return row[0]
            cur = self.db.execute(
                "INSERT INTO device (serial, model, firmware, device_type, info_json, first_seen, last_seen)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (serial, model, firmware, device_type, json.dumps(info) if info else None, now, now),
            )
            return cur.lastrowid

    def create_person(self, display_name: str | None = None, default_label: str | None = None, notes=None) -> int:
        with self.db:
            cur = self.db.execute(
                "INSERT INTO person (display_name, default_label, notes, created_at) VALUES (?, ?, ?, ?)",
                (display_name, default_label, notes, _utcnow()),
            )
            return cur.lastrowid

    def rename_person(self, person_id: int, display_name: str | None) -> None:
        with self.db:
            self.db.execute("UPDATE person SET display_name = ? WHERE person_id = ?", (display_name or None, person_id))

    def persons(self) -> list[Person]:
        rows = self.db.execute("SELECT person_id, display_name, default_label, notes FROM person ORDER BY person_id")
        return [Person(**dict(r)) for r in rows]

    def person_for_slot(self, device_id: int, slot: int) -> int | None:
        """Person für Benutzerplatz A/B; legt bei Bedarf „Benutzer A/B“ an. Slot 0 (Einzelbetrieb) → None."""
        label = formats.USER_SLOT_NAMES.get(slot)
        if label is None:
            return None
        row = self.db.execute(
            "SELECT person_id FROM slot_person WHERE device_id = ? AND slot = ?", (device_id, slot)
        ).fetchone()
        if row:
            return row[0]
        pid = self.create_person(None, label)
        with self.db:
            self.db.execute("INSERT INTO slot_person VALUES (?, ?, ?)", (device_id, slot, pid))
        return pid

    def set_slot_person(self, device_id: int, slot: int, person_id: int) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO slot_person VALUES (?, ?, ?)", (device_id, slot, person_id))

    # ------------------------------------------------------------------ Import

    def known_record_names(self, serial: str) -> set[str]:
        rows = self.db.execute(
            "SELECT r.record_name FROM recording r JOIN device d USING (device_id) WHERE d.serial = ?", (serial,)
        )
        return {r[0] for r in rows}

    def import_download(self, result: DownloadResult) -> ImportReport:
        info = result.info
        device_id = self.upsert_device(info.serial, info.model, info.firmware, info.device_type, info.raw)
        return self._import_records(device_id, result.records, result.files, info.transport)

    def import_files(self, serial: str, list_raw: bytes, files: dict[str, bytes], transport: str = "file") -> ImportReport:
        """Import aus lokal vorliegenden Gerätedateien (z. B. Testdaten)."""
        device_id = self.upsert_device(serial)
        return self._import_records(device_id, formats.parse_dlc_list(list_raw), files, transport)

    def _import_records(self, device_id, records, files, transport) -> ImportReport:
        rep = ImportReport(device_id=device_id)
        host_tz = _host_tz()
        for slot in sorted({r.user_slot for r in records}):  # „Benutzer A“ vor „Benutzer B“ anlegen
            self.person_for_slot(device_id, slot)
        for rec in records:
            data = files.get(rec.record_name)
            if data is None:
                continue
            try:
                ecg = formats.parse_ecg_file(data)
            except formats.FormatError as e:
                rep.errors[rec.record_name] = str(e)
                continue
            if w := ecg.plausibility_warnings():
                rep.warnings[rec.record_name] = w
            sha = self.blobs.put(data)
            existing = self.db.execute(
                "SELECT record_uuid, ecg_sha256 FROM recording WHERE device_id = ? AND record_name = ?",
                (device_id, rec.record_name),
            ).fetchone()
            if existing:
                if existing["ecg_sha256"] == sha:
                    rep.duplicates.append(rec.record_name)
                else:
                    with self.db:
                        self.db.execute(
                            "INSERT INTO import_conflict (record_uuid, new_sha256, detected_at) VALUES (?, ?, ?)",
                            (existing["record_uuid"], sha, _utcnow()),
                        )
                    rep.conflicts.append(rec.record_name)
                continue
            person_id = self.person_for_slot(device_id, rec.user_slot)
            ruuid = str(uuid.uuid4())
            now = _utcnow()
            with self.db:
                self.db.execute(
                    "INSERT INTO recording (record_uuid, device_id, record_name, recorded_at_local, host_tz,"
                    " device_user_slot, person_id, measure_mode, diagnosis, hr, qrs_ms, qt_ms, qtc_ms, st_mv, pvcs,"
                    " sample_rate_hz, n_samples, ecg_sha256, dlc_raw, transport, imported_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        ruuid, device_id, rec.record_name, rec.recorded_at.isoformat(), host_tz,
                        rec.user_slot, person_id, ecg.measure_mode.code, ecg.diagnosis.value,
                        ecg.hr, ecg.qrs_ms, ecg.qt_ms, ecg.qtc_ms, ecg.st_mv, ecg.pvcs,
                        ecg.sample_rate_hz, len(ecg.samples), sha, rec.raw, transport, now,
                    ),
                )
                self.db.execute(
                    "INSERT INTO assignment_history (record_uuid, old_person_id, new_person_id, changed_at, source)"
                    " VALUES (?, NULL, ?, ?, 'device')",
                    (ruuid, person_id, now),
                )
            rep.added.append(ruuid)
        return rep

    # ------------------------------------------------------------------ Abfragen / Zuordnung

    def recordings(
        self,
        person_id: int | None = None,
        unassigned: bool = False,
        date_from: _dt.date | None = None,
        date_to: _dt.date | None = None,
        uuids: list[str] | None = None,
        days: list[_dt.date] | None = None,
    ) -> list[sqlite3.Row]:
        sql = "SELECT r.*, d.serial FROM recording r JOIN device d USING (device_id) WHERE 1=1"
        args: list = []
        if person_id is not None:
            sql += " AND r.person_id = ?"
            args.append(person_id)
        if unassigned:
            sql += " AND r.person_id IS NULL"
        if date_from:
            sql += " AND r.recorded_at_local >= ?"
            args.append(date_from.isoformat())
        if date_to:
            sql += " AND r.recorded_at_local < ?"
            args.append((date_to + _dt.timedelta(days=1)).isoformat())
        if uuids:
            sql += f" AND r.record_uuid IN ({','.join('?' * len(uuids))})"
            args += uuids
        if days:
            sql += f" AND substr(r.recorded_at_local, 1, 10) IN ({','.join('?' * len(days))})"
            args += [d.isoformat() for d in days]
        sql += " ORDER BY r.recorded_at_local"
        return list(self.db.execute(sql, args))

    def recording_days(self) -> dict[_dt.date, int]:
        """Für die Kalenderansicht: Tag → Anzahl Aufnahmen."""
        rows = self.db.execute(
            "SELECT substr(recorded_at_local, 1, 10) AS day, COUNT(*) FROM recording GROUP BY day"
        )
        return {_dt.date.fromisoformat(r[0]): r[1] for r in rows}

    def assign(self, record_uuids: list[str], person_id: int | None, note: str | None = None) -> int:
        """Aufnahmen (einzeln oder gesammelt) einer Person zuordnen oder Zuordnung lösen; protokolliert."""
        changed = 0
        now = _utcnow()
        with self.db:
            for ruuid in record_uuids:
                row = self.db.execute("SELECT person_id FROM recording WHERE record_uuid = ?", (ruuid,)).fetchone()
                if row is None:
                    raise KeyError(ruuid)
                if row[0] == person_id:
                    continue
                self.db.execute("UPDATE recording SET person_id = ? WHERE record_uuid = ?", (person_id, ruuid))
                self.db.execute(
                    "INSERT INTO assignment_history (record_uuid, old_person_id, new_person_id, changed_at, source, note)"
                    " VALUES (?, ?, ?, ?, 'manual', ?)",
                    (ruuid, row[0], person_id, now, note),
                )
                changed += 1
        return changed

    def history(self, record_uuid: str) -> list[sqlite3.Row]:
        return list(
            self.db.execute(
                "SELECT * FROM assignment_history WHERE record_uuid = ? ORDER BY id", (record_uuid,)
            )
        )

    def ecg_bytes(self, record_uuid: str) -> bytes:
        row = self.db.execute("SELECT ecg_sha256 FROM recording WHERE record_uuid = ?", (record_uuid,)).fetchone()
        if row is None:
            raise KeyError(record_uuid)
        return self.blobs.get(row[0])

    def ecg(self, record_uuid: str) -> formats.EcgFile:
        return formats.parse_ecg_file(self.ecg_bytes(record_uuid))

    # ------------------------------------------------------------------ Automatische Analyse

    def save_analysis(self, record_uuid: str, result: AnalysisResult) -> None:
        """Speichert ein Ergebnis zusätzlich zu den Rohdaten; gleiche Engine-Version + Parameter ersetzt das alte."""
        row = self.db.execute("SELECT ecg_sha256 FROM recording WHERE record_uuid = ?", (record_uuid,)).fetchone()
        if row is None:
            raise KeyError(record_uuid)
        params_hash = hashlib.sha256(json.dumps(result.params, sort_keys=True).encode()).hexdigest()
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO analysis (record_uuid, engine, engine_version, params_hash, input_sha256,"
                " created_at, result_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (record_uuid, result.engine, result.engine_version, params_hash, row[0], result.created_at,
                 json.dumps(result.to_dict(), ensure_ascii=False)),
            )

    def analyses(self, record_uuid: str) -> list[AnalysisResult]:
        """Alle gespeicherten Ergebnisse einer Aufnahme, neueste zuerst."""
        rows = self.db.execute(
            "SELECT result_json FROM analysis WHERE record_uuid = ? ORDER BY created_at DESC, id DESC", (record_uuid,)
        )
        return [AnalysisResult.from_dict(json.loads(r[0])) for r in rows]

    def latest_analyses(self, record_uuid: str) -> dict[str, AnalysisResult]:
        """Je Engine das neueste Ergebnis."""
        out: dict[str, AnalysisResult] = {}
        for r in self.analyses(record_uuid):
            out.setdefault(r.engine, r)
        return out

    # ------------------------------------------------------------------ Notizen

    def note(self, record_uuid: str) -> Note:
        row = self.db.execute("SELECT text, tags, updated_at FROM recording_note WHERE record_uuid = ?",
                              (record_uuid,)).fetchone()
        return Note(row[0], tuple(json.loads(row[1])), row[2]) if row else Note()

    def notes(self) -> dict[str, Note]:
        """record_uuid → Notiz (nur Aufnahmen mit Notiz)."""
        return {r[0]: Note(r[1], tuple(json.loads(r[2])), r[3])
                for r in self.db.execute("SELECT record_uuid, text, tags, updated_at FROM recording_note")}

    def set_note(self, record_uuid: str, text: str, tags=()) -> Note:
        """Notiz speichern (leer: löschen). Unbekannte Schlagworte werden abgelehnt."""
        if self.db.execute("SELECT 1 FROM recording WHERE record_uuid = ?", (record_uuid,)).fetchone() is None:
            raise KeyError(record_uuid)
        unknown = set(tags) - set(NOTE_TAGS)
        if unknown:
            raise ValueError(f"Unbekannte Schlagworte: {sorted(unknown)}")
        tags = tuple(t for t in NOTE_TAGS if t in set(tags))  # Reihenfolge fest nach NOTE_TAGS
        note = Note(text.strip(), tags, _utcnow())
        with self.db:
            if note:
                self.db.execute("INSERT OR REPLACE INTO recording_note VALUES (?, ?, ?, ?)",
                                (record_uuid, note.text, json.dumps(list(tags)), note.updated_at))
            else:
                self.db.execute("DELETE FROM recording_note WHERE record_uuid = ?", (record_uuid,))
        return note

    def hint_codes(self) -> dict[str, set[str]]:
        """record_uuid → Hinweis-Codes aus dem neuesten Ergebnis je Engine (für Filter und Verlauf)."""
        latest: dict[tuple[str, str], str] = {}
        for uid, engine, js in self.db.execute(
                "SELECT record_uuid, engine, result_json FROM analysis ORDER BY created_at, id"):
            latest[(uid, engine)] = js  # spätere überschreiben frühere
        out: dict[str, set[str]] = {}
        for (uid, _), js in latest.items():
            out.setdefault(uid, set()).update(h["code"] for h in json.loads(js).get("hints", []))
        return out

    def analyzed_engines(self, versions: dict[str, str] | None = None) -> dict[str, set[str]]:
        """record_uuid → Engines mit Ergebnis.

        Mit ``versions`` (Engine → aktuelle Version) zählen nur Ergebnisse dieser Version; Ergebnisse älterer
        Engine-Versionen gelten dann als fehlend und werden beim „Überspringen“ neu berechnet.
        """
        out: dict[str, set[str]] = {}
        for r in self.db.execute("SELECT DISTINCT record_uuid, engine, engine_version FROM analysis"):
            if versions is None or versions.get(r[1]) == r[2]:
                out.setdefault(r[0], set()).add(r[1])
        return out
