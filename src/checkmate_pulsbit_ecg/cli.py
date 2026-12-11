"""Kommandozeile für Checkmate Pulsbit ECG (Skripte, Tests; die Oberfläche bietet dasselbe).

Beispiele:
  checkmate-pulsbit-ecg read --usb              # USB-Modus am Gerät einschalten, dann alles Neue holen
  checkmate-pulsbit-ecg read --ble [--set-time] # Bluetooth am Gerät einschalten
  checkmate-pulsbit-ecg list
  checkmate-pulsbit-ecg persons
  checkmate-pulsbit-ecg rename-person 1 "Erika"
  checkmate-pulsbit-ecg assign --to 1 --unassigned
  checkmate-pulsbit-ecg assign --to 2 <record_uuid> ...
  checkmate-pulsbit-ecg history <record_uuid>
  checkmate-pulsbit-ecg set-backups 20
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from . import APP_ID, APP_NAME, DISCLAIMER_DE, __version__
from .archive import Archive
from .config import default_data_dir, migrate_legacy_data
from .device import formats




def _p(msg: str) -> None:
    print(msg, file=sys.stderr)


async def _read(archive: Archive, args) -> int:
    from .device.link import BleLink, UsbLink
    from .device.session import download

    if args.usb:
        _p("Bitte am Gerät den USB-Modus einschalten …")
        link = UsbLink.open_when_ready(wait_s=args.wait, progress=_p)
    else:
        link = await BleLink.connect(args.address, progress=_p)
    try:
        if args.set_time:
            if not args.ble:
                _p("Uhr stellen geht nur über Bluetooth – übersprungen.")
            else:
                await link.set_time()
                _p("Geräteuhr auf Rechnerzeit gestellt.")
        info = await link.device_info()
        res = await download(link, archive.known_record_names(info.serial), progress=_p)
    finally:
        await link.close()
    rep = archive.import_download(res)
    print(f"neu: {len(rep.added)}, schon im Archiv: {len(res.skipped)}, "
          f"nicht abrufbar: {len(res.missing)}, Konflikte: {len(rep.conflicts)}, Fehler: {len(rep.errors)}")
    for name in rep.conflicts:
        print(f"  KONFLIKT {name}: gleiche Aufnahme mit anderem Inhalt – nichts überschrieben")
    for name, err in rep.errors.items():
        print(f"  FEHLER {name}: {err}")
    _print_warnings(rep)
    if len(res.records) >= formats.DEVICE_CAPACITY - 10:
        print(f"Hinweis: {len(res.records)} von {formats.DEVICE_CAPACITY} Speicherplätzen belegt.")
    return 0


def _import_dir(archive: Archive, args) -> int:
    d = Path(args.dir)
    list_raw = (d / formats.LIST_FILE).read_bytes()
    files = {}
    for rec in formats.parse_dlc_list(list_raw):
        p = d / rec.record_name
        if p.exists():
            files[rec.record_name] = p.read_bytes()
    rep = archive.import_files(args.serial, list_raw, files)
    print(f"neu: {len(rep.added)}, Dubletten: {len(rep.duplicates)}, Konflikte: {len(rep.conflicts)}, Fehler: {len(rep.errors)}")
    _print_warnings(rep)
    return 0


def _print_warnings(rep) -> None:
    for name, ws in rep.warnings.items():
        print(f"  HINWEIS {name}: {', '.join(ws)}")


def _duration(r) -> str:
    s = round(r["n_samples"] / r["sample_rate_hz"])
    return f"{s // 60}:{s % 60:02d}"


def _list(archive: Archive, args) -> int:
    persons = {p.person_id: p.label() for p in archive.persons()}
    for r in archive.recordings():
        ecg_mode = formats.measure_mode(r["measure_mode"])
        diag = formats.DeviceDiagnosis(r["diagnosis"])
        slot = formats.USER_SLOT_NAMES.get(r["device_user_slot"]) or "–"
        person = persons.get(r["person_id"], "(nicht zugeordnet)")
        print(f"{r['record_uuid']}  {r['recorded_at_local'].replace('T', ' ')}  Gerät:{slot}  {person:<18} "
              f"{_duration(r):>5}  HR {r['hr']:>3}  {ecg_mode.lead:<10} {ecg_mode.electrodes:<8} {', '.join(diag.flags)}")
    return 0


def _persons(archive: Archive, args) -> int:
    for p in archive.persons():
        n = len(archive.recordings(person_id=p.person_id))
        print(f"{p.person_id:>3}  {p.label():<24} {n} Aufnahmen")
    print(f"  –  (nicht zugeordnet)          {len(archive.recordings(unassigned=True))} Aufnahmen")
    return 0


def _assign(archive: Archive, args) -> int:
    uuids = list(args.uuids)
    if args.unassigned:
        uuids += [r["record_uuid"] for r in archive.recordings(unassigned=True)]
    if not uuids:
        _p("Keine Aufnahmen angegeben.")
        return 2
    target = None if args.to == "none" else int(args.to)
    print(f"{archive.assign(uuids, target, note=args.note)} Aufnahmen umgehängt.")
    return 0


def _select(archive: Archive, args) -> list | None:
    import datetime as dt

    if not (args.all or args.uuids or args.date_from or args.date_to or args.day or args.person is not None):
        _p("Auswahl fehlt: --all, --from/--to, --day, --person oder record_uuids angeben.")
        return None
    rows = archive.recordings(
        person_id=args.person,
        date_from=dt.date.fromisoformat(args.date_from) if args.date_from else None,
        date_to=dt.date.fromisoformat(args.date_to) if args.date_to else None,
        days=[dt.date.fromisoformat(d) for d in args.day] or None,
        uuids=args.uuids or None,
    )
    if not rows:
        _p("Keine passenden Aufnahmen.")
        return None
    return rows


def _add_selection(sp) -> None:
    sp.add_argument("--filter", default="raw", choices=["raw", "monitor", "diagnostic"])
    sp.add_argument("--all", action="store_true", help="alle Aufnahmen")
    sp.add_argument("--person", type=int, help="nur diese person_id")
    sp.add_argument("--from", dest="date_from", help="ab Datum JJJJ-MM-TT")
    sp.add_argument("--to", dest="date_to", help="bis Datum JJJJ-MM-TT (einschließlich)")
    sp.add_argument("--day", action="append", default=[], help="einzelner Tag JJJJ-MM-TT (mehrfach möglich)")
    sp.add_argument("uuids", nargs="*")


def _report(archive: Archive, args) -> int:
    from .config import use_headless_qt_if_needed

    use_headless_qt_if_needed()
    from PySide6.QtGui import QGuiApplication

    from .dsp.filters import PROFILES
    from .gui.app import install_translators
    from .gui.report import create_report

    rows = _select(archive, args)
    if rows is None:
        return 2
    app = QGuiApplication.instance() or QGuiApplication([])
    install_translators(app, args.lang)
    path = create_report(archive, [r["record_uuid"] for r in rows], Path(args.out), args.variant,
                         PROFILES[args.filter], add_trend=args.trend)
    print(f"Bericht ({args.variant}, {len(rows)} Aufnahmen) geschrieben: {path}")
    return 0


def _export(archive: Archive, args) -> int:
    from .dsp.filters import PROFILES
    from .export import FORMATS, export_recordings

    rows = _select(archive, args)
    if rows is None:
        return 2
    fmts = FORMATS if args.format == ["all"] else args.format
    res = export_recordings(archive, [r["record_uuid"] for r in rows], Path(args.out), fmts, PROFILES[args.filter])
    print(f"{res.count} Aufnahmen exportiert nach {res.directory} ({len(res.files)} Dateien, Filter: {args.filter})")
    return 0


def _analyze(archive: Archive, args) -> int:
    from .analysis import AnalysisInput, registry

    rows = _select(archive, args)
    if rows is None:
        return 2
    keys = args.engine or [e.key for e in registry.available_engines()]
    for k in keys:
        ok, reason = registry.engine(k).available()
        if not ok:
            _p(f"Engine {k} nicht verfügbar: {reason}")
            return 2
    have = archive.analyzed_engines({k: registry.engine(k).version for k in keys})  # ältere Versionen neu
    n = 0
    for r in rows:
        u = r["record_uuid"]
        todo = [k for k in keys if args.force or k not in have.get(u, set())]
        if not todo:
            continue
        inp = AnalysisInput.from_ecg(archive.ecg(u))
        for k in todo:
            res = registry.engine(k).analyze(inp)
            archive.save_analysis(u, res)
            n += 1
            hints = ",".join(h.code for h in res.hints) if res.quality.ok else "quality:" + ",".join(res.quality.reasons)
            print(f"{r['recorded_at_local']}  {u[:8]}  {k:<16} {res.metrics.get('hr_bpm', '–')!s:>6}/min  {hints}")
    _p(f"{n} Ergebnisse gespeichert (Hinweise, keine Diagnose).")
    return 0


def _history(archive: Archive, args) -> int:
    persons = {p.person_id: p.label() for p in archive.persons()}
    for h in archive.history(args.uuid):
        old = persons.get(h["old_person_id"], "–")
        new = persons.get(h["new_person_id"], "–")
        print(f"{h['changed_at']}  {h['source']:<6}  {old} → {new}  {h['note'] or ''}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog=APP_ID, description=f"{APP_NAME} {__version__} – {DISCLAIMER_DE}")
    ap.add_argument("--data-dir", type=Path, default=None, help="Archivordner (Standard: Benutzerprofil)")
    ap.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("read", help="Gerät auslesen und neue Aufnahmen archivieren")
    g = r.add_mutually_exclusive_group(required=True)
    g.add_argument("--usb", action="store_true")
    g.add_argument("--ble", action="store_true")
    r.add_argument("--address", help="BLE-Adresse (sonst erstes Gerät „Pulsebit …“)")
    r.add_argument("--wait", type=float, default=120, help="USB: Sekunden warten auf den USB-Modus")
    r.add_argument("--set-time", action="store_true", help="SCHREIBEND: Geräteuhr stellen (nur BLE)")

    i = sub.add_parser("import-dir", help="Gerätedateien aus einem Ordner importieren (1dlc.dat + Aufnahmen)")
    i.add_argument("dir")
    i.add_argument("--serial", required=True, help="Seriennummer des Geräts")

    sub.add_parser("list", help="Aufnahmen auflisten")
    sub.add_parser("persons", help="Personen auflisten")
    rp = sub.add_parser("rename-person", help="Person benennen (leer = Standardname)")
    rp.add_argument("person_id", type=int)
    rp.add_argument("name", nargs="?", default="")
    a = sub.add_parser("assign", help="Aufnahmen einer Person zuordnen")
    a.add_argument("--to", required=True, help="person_id oder 'none'")
    a.add_argument("--unassigned", action="store_true", help="alle nicht zugeordneten Aufnahmen")
    a.add_argument("--note")
    a.add_argument("uuids", nargs="*")
    h = sub.add_parser("history", help="Zuordnungshistorie einer Aufnahme")
    h.add_argument("uuid")
    x = sub.add_parser("export", help="Aufnahmen exportieren (Original, CSV, JSON, EDF+, WFDB)")
    x.add_argument("--out", required=True, help="Zielordner")
    x.add_argument("--format", nargs="+", default=["all"],
                   choices=["all", "original", "csv", "json", "edf", "wfdb"])
    _add_selection(x)
    rp_ = sub.add_parser("report", help="PDF-Bericht erzeugen (ausführlich, kompakt, Verlauf)")
    rp_.add_argument("--out", required=True, help="PDF-Datei")
    rp_.add_argument("--variant", default="detailed", choices=["detailed", "compact", "trend"])
    rp_.add_argument("--trend", action="store_true", help="Verlaufstabelle anhängen")
    rp_.add_argument("--lang", default="de", help="Sprache des Berichts (de, en, …)")
    _add_selection(rp_)
    an = sub.add_parser("analyze", help="Automatische Analyse (Hinweise, keine Diagnose) rechnen und speichern")
    an.add_argument("--engine", action="append", choices=["checkmate-basic", "neurokit2"],
                    help="Engine (mehrfach möglich; Standard: alle installierten)")
    an.add_argument("--force", action="store_true", help="auch Aufnahmen mit vorhandenem Ergebnis neu rechnen")
    _add_selection(an)
    b = sub.add_parser("set-backups", help="Anzahl der Backups beim Start")
    b.add_argument("count", type=int)

    args = ap.parse_args(argv)
    _p(DISCLAIMER_DE)
    if args.data_dir is None:
        old = migrate_legacy_data(default_data_dir())
        if old:
            _p(f"Archiv der Vorgängerversion übernommen (kopiert) aus {old}")
    archive = Archive(args.data_dir or default_data_dir())
    try:
        if args.cmd == "read":
            return asyncio.run(_read(archive, args))
        if args.cmd == "import-dir":
            return _import_dir(archive, args)
        if args.cmd == "list":
            return _list(archive, args)
        if args.cmd == "persons":
            return _persons(archive, args)
        if args.cmd == "rename-person":
            archive.rename_person(args.person_id, args.name)
            return 0
        if args.cmd == "assign":
            return _assign(archive, args)
        if args.cmd == "analyze":
            return _analyze(archive, args)
        if args.cmd == "report":
            return _report(archive, args)
        if args.cmd == "export":
            return _export(archive, args)
        if args.cmd == "history":
            return _history(archive, args)
        if args.cmd == "set-backups":
            archive.set_setting("backup_keep", str(args.count))
            return 0
    finally:
        archive.close()
    return 1


if __name__ == "__main__":
    sys.exit(main())
