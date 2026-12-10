"""Export ausgewählter Aufnahmen (einzeln, Auswahl, Zeitraum, komplett – die Auswahl trifft der Aufrufer).

Ordnerstruktur eines Exports::

    <ziel>/
      LIESMICH.txt                Hinweis „experimentell, kein Medizinprodukt“, Programm, Version (DE/EN)
      export_manifest.json        Programm, Version, URL, Filter, Liste aller Aufnahmen
      original/1dlc.dat           Listeneinträge der exportierten Aufnahmen (mit ``import-dir`` wieder einlesbar)
      original/<recordName>       unveränderte Gerätedateien
      csv/<basis>.csv             time_s, raw, mv (mv ggf. gefiltert)
      csv/<basis>_beats.csv       R-Zacken der automatischen Analyse je Engine (falls vorhanden)
      json/<basis>.json           Metadaten, Messwerte, Befund, Zuordnung + Historie, Rohsamples
      edf/<basis>.edf             EDF+C
      wfdb/<basis>.hea/.dat       WFDB Format 16
      wfdb/<basis>.qrs            R-Zacken der ersten Engine als WFDB-Annotation (Code „Q“, nicht klassifiziert)

Ergebnisse der automatischen Analyse (Hinweise, keine Diagnose, mit Engine und Version) stehen im JSON unter
``automatic_analysis`` und, wenn ``include_analysis`` gesetzt ist, zusätzlich als Schlag-CSV und WFDB-Annotation.

``<basis>`` = ``YYYYMMDD_HHMMSS_<SN>``. Gefiltert wird nur auf Wunsch (``spec``); das Original bleibt immer roh.
"""

from __future__ import annotations

import datetime as _dt
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .. import APP_NAME, DISCLAIMER_DE, DISCLAIMER_EN, PROJECT_URL, TRADEMARK_DE, TRADEMARK_EN, __version__
from ..archive import Archive
from ..device import formats
from ..dsp.filters import FilterSpec, apply
from .edf import write_edf
from .wfdb import write_wfdb, write_wfdb_annotations

FORMATS = ("original", "csv", "json", "edf", "wfdb")


@dataclass
class ExportResult:
    directory: Path
    count: int
    files: list[Path] = field(default_factory=list)


def _basis(row) -> str:
    t = _dt.datetime.fromisoformat(row["recorded_at_local"])
    return f"{t:%Y%m%d_%H%M%S}_{row['serial']}"


def _program() -> dict:
    return {"name": APP_NAME, "version": __version__, "url": PROJECT_URL,
            "disclaimer": {"de": DISCLAIMER_DE, "en": DISCLAIMER_EN},
            "trademark": {"de": TRADEMARK_DE, "en": TRADEMARK_EN}}


def export_recordings(
    archive: Archive,
    record_uuids: list[str],
    target: Path,
    formats_: tuple[str, ...] | list[str] = FORMATS,
    spec: FilterSpec | None = None,
    include_analysis: bool = True,
) -> ExportResult:
    unknown = set(formats_) - set(FORMATS)
    if unknown:
        raise ValueError(f"Unbekannte Formate: {', '.join(sorted(unknown))}")
    spec = spec or FilterSpec()
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    rows = archive.recordings(uuids=record_uuids) if record_uuids else []
    persons = {p.person_id: p.label() for p in archive.persons()}
    person_names = {p.person_id: p.display_name for p in archive.persons()}
    devices = {r["device_id"]: dict(r) for r in archive.db.execute("SELECT * FROM device")}
    res = ExportResult(directory=target, count=len(rows))
    created = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")

    def out(sub: str, name: str) -> Path:
        d = target / sub
        d.mkdir(exist_ok=True)
        p = d / name
        res.files.append(p)
        return p

    order: list[str] = []
    if include_analysis:
        from ..analysis import registry

        order = [e.key for e in registry.engines()]
    manifest_records = []
    dlc_lines = []
    for row in rows:
        ruuid = row["record_uuid"]
        raw_bytes = archive.ecg_bytes(ruuid)
        ecg = formats.parse_ecg_file(raw_bytes)
        dev = devices[row["device_id"]]
        start = _dt.datetime.fromisoformat(row["recorded_at_local"])
        basis = _basis(row)
        fs = ecg.sample_rate_hz
        mv_raw = ecg.millivolts
        mv = apply(mv_raw, fs, spec)
        digital = ecg.samples if spec.is_raw else np.clip(np.round(mv / formats.MV_PER_LSB), -32768, 32767).astype("<i2")
        mode = ecg.measure_mode
        person = persons.get(row["person_id"])
        equipment = f"Checkme_Plus_SN{dev['serial']}_FW{dev['firmware'] or '?'}"

        meta = {
            "record_uuid": ruuid,
            "record_name": row["record_name"],
            "recorded_at_local": row["recorded_at_local"],
            "host_timezone_at_import": row["host_tz"],
            "device": {"serial": dev["serial"], "firmware": dev["firmware"], "model": dev["model"],
                       "device_type": dev["device_type"]},
            "device_user_slot": formats.USER_SLOT_NAMES.get(row["device_user_slot"]),
            "person": person,
            "measure_mode": {"code": mode.code, "electrodes": mode.electrodes, "placement": mode.placement,
                             "lead": mode.lead},
            "device_measurements": {"hr_bpm": ecg.hr, "qrs_ms": ecg.qrs_ms, "qt_ms": ecg.qt_ms,
                                    "qtc_ms": ecg.qtc_ms, "st_mv": ecg.st_mv, "pvcs": ecg.pvcs},
            "device_diagnosis": {"value": ecg.diagnosis.value, "flags": ecg.diagnosis.flags,
                                 "texts": ecg.diagnosis.texts,
                                 "note": "Automatische Auswertung des Geräts, keine ärztliche Diagnose."},
            "sample_rate_hz": fs,
            "n_samples": len(ecg.samples),
            "duration_s": round(ecg.duration_s, 3),
            "nominal_duration_s": ecg.nominal_duration_s,
            "plausibility_warnings": ecg.plausibility_warnings(),
            "mv_per_lsb": formats.MV_PER_LSB,
            "filter": {"spec": spec.to_dict(), "description": spec.describe()},
            "original_sha256": row["ecg_sha256"],
        }
        note = archive.note(ruuid)
        if note:
            meta["note"] = note.to_dict()  # Notiz und Symptom-Schlagworte des Nutzers
        analyses = []
        if include_analysis:
            found = archive.latest_analyses(ruuid)
            analyses = sorted(found.values(), key=lambda a: order.index(a.engine) if a.engine in order else len(order))
        meta["automatic_analysis"] = {
            "note": "Hinweis, keine Diagnose / hint, not a diagnosis",
            "results": [a.to_dict() for a in analyses],
        }
        manifest_records.append({"basis": basis, **{k: meta[k] for k in
                                ("record_uuid", "record_name", "recorded_at_local", "person", "device_user_slot")},
                                 **({"note": meta["note"]} if "note" in meta else {})})

        if "original" in formats_:
            out("original", row["record_name"]).write_bytes(raw_bytes)
            dlc_lines.append(bytes(row["dlc_raw"]))
        if "csv" in formats_:
            t = np.arange(len(mv)) / fs
            with out("csv", f"{basis}.csv").open("w", encoding="utf-8", newline="\n") as f:
                f.write("time_s,raw,mv\n")
                for ti, ri, mi in zip(t, ecg.samples, mv):
                    f.write(f"{ti:.3f},{int(ri)},{mi:.5f}\n")
            if analyses:
                with out("csv", f"{basis}_beats.csv").open("w", encoding="utf-8", newline="\n") as f:
                    f.write("engine,engine_version,sample,time_s\n")
                    for a in analyses:
                        for b in a.beats:
                            f.write(f"{a.engine},{a.engine_version},{b},{b / fs:.3f}\n")
        if "json" in formats_:
            doc = {"program": _program(), "exported_at": created, **meta,
                   "hr_series": list(ecg.hr_series),
                   "assignment_history": [
                       {"changed_at": h["changed_at"], "source": h["source"], "note": h["note"],
                        "from": persons.get(h["old_person_id"]), "to": persons.get(h["new_person_id"])}
                       for h in archive.history(ruuid)],
                   "samples_raw": [int(v) for v in ecg.samples]}
            out("json", f"{basis}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        if "edf" in formats_:
            p = out("edf", f"{basis}.edf")
            write_edf(p, digital, fs, formats.MV_PER_LSB, start,
                      patient_name=person_names.get(row["person_id"]) or person,
                      equipment=equipment, label=f"ECG {mode.lead}",
                      prefilter=("" if spec.is_raw else spec.describe())[:80],
                      annotations=[(0, f"{APP_NAME} {__version__}: not a medical device")]
                      + [(0, f"auto hint {a.engine} {a.engine_version}: "
                             + ",".join(h.code for h in a.hints) if a.quality.ok else
                          f"auto hint {a.engine} {a.engine_version}: signal quality insufficient")
                         for a in analyses])
        if "wfdb" in formats_:
            d = target / "wfdb"
            d.mkdir(exist_ok=True)
            write_wfdb(d, basis, digital, fs, formats.MV_PER_LSB, start, description=f"ECG {mode.lead}",
                       comments=[f"{APP_NAME} {__version__} {PROJECT_URL}", DISCLAIMER_EN,
                                 f"device: {equipment}", f"person: {person or '-'}",
                                 f"device diagnosis: {', '.join(ecg.diagnosis.texts)}",
                                 f"filter: {spec.describe()}"])
            res.files += [d / f"{basis}.hea", d / f"{basis}.dat"]
            if analyses and analyses[0].beats:
                res.files.append(write_wfdb_annotations(d, basis, "qrs", analyses[0].beats))

    if "original" in formats_ and dlc_lines:
        out("original", formats.LIST_FILE).write_bytes(b"".join(dlc_lines))

    manifest = {"program": _program(), "exported_at": created, "formats": list(formats_),
                "filter": {"spec": spec.to_dict(), "description": spec.describe()},
                "count": len(rows), "records": manifest_records}
    p = target / "export_manifest.json"
    p.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    res.files.append(p)
    readme = target / "LIESMICH.txt"
    readme.write_text(
        f"{APP_NAME} {__version__} – {PROJECT_URL}\n\n{DISCLAIMER_DE}\n{DISCLAIMER_EN}\n\n"
        f"Export vom / exported at {created}: {len(rows)} Aufnahme(n) / recording(s).\n"
        f"Filter: {spec.describe()}\n"
        "Die Dateien enthalten Gesundheitsdaten. / The files contain health data.\n\n"
        f"{TRADEMARK_DE}\n{TRADEMARK_EN}\n",
        encoding="utf-8")
    res.files.append(readme)
    return res
