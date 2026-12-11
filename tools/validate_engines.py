"""Prüft die Analyse-Engines gegen öffentliche PhysioNet-Datenbanken (nicht Teil von CI, braucht Netz).

- ``mitdb`` (MIT-BIH Arrhythmia, 360 Hz → 250 Hz): R-Zacken-Erkennung, Sensitivität (Se) und positiver
  Vorhersagewert (PPV), Toleranz 150 ms, Abschnitte wie am Gerät (Standard 30 s).
- ``afdb`` (MIT-BIH Atrial Fibrillation, 250 Hz): Vorhofflimmern-Hinweis je Abschnitt gegen die Rhythmus-Annotation
  (Abschnitt gilt als AF, wenn ≥ 50 % in „(AFIB“ liegen). Nur Abschnitte mit ausreichender Signalqualität zählen.

- ``qtdb`` (QT Database, 250 Hz, manuelle Abgrenzung ``q1c``): QRS-Breite, QT und PR je Aufnahme (Median) gegen die
  Referenz; 30-s-Abschnitt um die annotierten Schläge, Kanal 1. Nur Engines, die Intervalle ausgeben.

Aufruf (Dev-Umgebung, wfdb ist Dev-Abhängigkeit)::

    uv run python tools/validate_engines.py --db mitdb
    uv run python tools/validate_engines.py --db afdb --stride 10
    uv run python tools/validate_engines.py --db qtdb
    uv run python tools/validate_engines.py --db mitdb --records 100 101 --markdown docs/validation.md

Die Daten werden nur gelesen (PhysioNet, Open Data Commons Attribution), nichts davon kommt ins Repository.
"""

from __future__ import annotations

import argparse
import sys
import time
import warnings
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from checkmate_pulsbit_ecg.analysis import AnalysisInput, registry  # noqa: E402

FS = 250.0
BEAT_SYMBOLS = set("NLRBAaJSVrFejnE/fQ?")
MITDB = [100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 111, 112, 113, 114, 115, 116, 117, 118, 119, 121, 122,
         123, 124, 200, 201, 202, 203, 205, 207, 208, 209, 210, 212, 213, 214, 215, 217, 219, 220, 221, 222, 223, 228,
         230, 231, 232, 233, 234]
AFDB = ["04015", "04043", "04048", "04126", "04746", "04908", "04936", "05091", "05121", "05261", "06426", "06453",
        "06995", "07162", "07859", "07879", "07910", "08215", "08219", "08378", "08405", "08434", "08455"]


def _wfdb():
    import wfdb

    warnings.filterwarnings("ignore", category=DeprecationWarning)
    warnings.filterwarnings("ignore", category=FutureWarning)  # pn_dir: neue wfdb-Pfadsyntax, alte geht weiter
    return wfdb


def _match(found: np.ndarray, truth: np.ndarray, tol: int) -> tuple[int, int, int]:
    """(TP, FN, FP) bei eindeutiger Zuordnung innerhalb ±tol Samples."""
    found = np.sort(found)
    used = np.zeros(len(found), dtype=bool)
    tp = 0
    for t in truth:
        i = np.searchsorted(found, t)
        best = None
        for j in (i - 1, i):
            if 0 <= j < len(found) and not used[j] and abs(found[j] - t) <= tol:
                if best is None or abs(found[j] - t) < abs(found[best] - t):
                    best = j
        if best is not None:
            used[best] = True
            tp += 1
    return tp, len(truth) - tp, int((~used).sum())


def validate_mitdb(engines, records, seconds: float) -> dict:
    wfdb = _wfdb()
    stats = {e.key: defaultdict(int) for e in engines}
    for rec in records:
        r = wfdb.rdrecord(str(rec), pn_dir="mitdb", channels=[0])
        ann = wfdb.rdann(str(rec), "atr", pn_dir="mitdb")
        fs0 = r.fs
        x = signal.resample_poly(r.p_signal[:, 0], 25, 36) if fs0 == 360 else r.p_signal[:, 0]
        beats = np.array([s for s, sym in zip(ann.sample, ann.symbol) if sym in BEAT_SYMBOLS]) * FS / fs0
        beats = np.round(beats).astype(int)
        n_seg = int(len(x) // (seconds * FS))
        for k in range(n_seg):
            a, b = int(k * seconds * FS), int((k + 1) * seconds * FS)
            seg = x[a:b]
            truth = beats[(beats >= a + 0.1 * FS) & (beats < b - 0.1 * FS)] - a  # Ränder auslassen
            for e in engines:
                res = e.analyze(AnalysisInput(seg, FS))
                found = np.asarray(res.beats)
                found = found[(found >= 0.1 * FS) & (found < len(seg) - 0.1 * FS)]
                tp, fn, fp = _match(found, truth, int(0.15 * FS))
                s = stats[e.key]
                s["tp"] += tp
                s["fn"] += fn
                s["fp"] += fp
                s["segments"] += 1
                s["quality_ok"] += int(res.quality.ok)
        print(f"  mitdb {rec}: {n_seg} Abschnitte", file=sys.stderr)
    return stats


def validate_afdb(engines, records, seconds: float, stride: int) -> dict:
    wfdb = _wfdb()
    stats = {e.key: defaultdict(int) for e in engines}
    for rec in records:
        try:
            hdr = wfdb.rdheader(rec, pn_dir="afdb")
            ann = wfdb.rdann(rec, "atr", pn_dir="afdb")
        except Exception as ex:  # noqa: BLE001 – einige Datensätze haben kein Signal
            print(f"  afdb {rec}: übersprungen ({ex})", file=sys.stderr)
            continue
        if hdr.fs != FS:
            continue
        # AF-Maske aus den Rhythmuswechseln
        n = hdr.sig_len
        af = np.zeros(n, dtype=bool)
        cur, start = None, 0
        for s, note in list(zip(ann.sample, ann.aux_note)) + [(n, None)]:
            if cur == "(AFIB":
                af[start:s] = True
            if note:
                cur, start = note.strip("\x00"), s
        seg_len = int(seconds * FS)
        for k in range(0, n // seg_len, stride):
            a = k * seg_len
            try:
                r = wfdb.rdrecord(rec, pn_dir="afdb", channels=[0], sampfrom=a, sampto=a + seg_len)
            except Exception:  # noqa: BLE001
                continue
            seg = np.nan_to_num(r.p_signal[:, 0])
            truth_af = af[a:a + seg_len].mean() >= 0.5
            for e in engines:
                res = e.analyze(AnalysisInput(seg, FS))
                s = stats[e.key]
                s["segments"] += 1
                if not res.quality.ok:
                    s["quality_rejected"] += 1
                    continue
                hint = any(h.code == "irregular_rhythm_af_suspected" for h in res.hints)
                s[("tp" if hint else "fn") if truth_af else ("fp" if hint else "tn")] += 1
        print(f"  afdb {rec}: fertig", file=sys.stderr)
    return stats


def _qtdb_reference(ann) -> tuple[float | None, float | None, float | None]:
    """Median von QRS, QT und PR (ms) aus der manuellen Abgrenzung: „(“ N „)“, t „)“, „(“ p."""
    s, x = ann.symbol, ann.sample
    qrs, qt, pr = [], [], []
    for i, c in enumerate(s):
        if not (c == "N" and 0 < i < len(s) - 1 and s[i - 1] == "(" and s[i + 1] == ")"):
            continue
        on, off = x[i - 1], x[i + 1]
        qrs.append(off - on)
        for j in range(i + 2, min(i + 8, len(s) - 1)):
            if s[j] == "N":
                break
            if s[j] == "t":
                if s[j + 1] == ")":
                    qt.append(x[j + 1] - on)
                break
        for j in range(i - 2, max(i - 6, 0), -1):
            if s[j] == "p":
                if s[j - 1] == "(":
                    pr.append(on - x[j - 1])
                break

    def med(v):
        return float(np.median(v)) * 1000 / FS if len(v) >= 3 else None

    return med(qrs), med(qt), med(pr)


def validate_qtdb(engines, records, seconds: float) -> dict:
    wfdb = _wfdb()
    stats = {e.key: defaultdict(list) for e in engines}
    for rec in records:
        try:
            ann = wfdb.rdann(rec, "q1c", pn_dir="qtdb")
        except Exception:  # noqa: BLE001 – nicht alle Datensätze haben eine manuelle Abgrenzung
            continue
        ref = _qtdb_reference(ann)
        if ref[0] is None:
            continue
        centre = (int(ann.sample[0]) + int(ann.sample[-1])) // 2
        a = max(0, centre - int(seconds * FS / 2))
        r = wfdb.rdrecord(rec, pn_dir="qtdb", channels=[0], sampfrom=a, sampto=a + int(seconds * FS))
        seg = np.nan_to_num(r.p_signal[:, 0])
        for e in engines:
            m = e.analyze(AnalysisInput(seg, FS)).metrics
            s = stats[e.key]
            s["records"].append(rec)
            for key, idx in (("qrs_ms", 0), ("qt_ms", 1), ("pr_ms", 2)):
                if ref[idx] is not None:
                    s[f"{key}_n"].append(1)
                    if m.get(key) is not None:
                        s[key].append(float(m[key]) - ref[idx])
        print(f"  qtdb {rec}: fertig", file=sys.stderr)
    return stats


def _pct(a: int, b: int) -> str:
    return f"{100 * a / b:.2f} %" if b else "–"


def report(db: str, stats: dict, engines, args, dt_s: float) -> str:
    names = {e.key: f"{e.name} {e.version}" for e in engines}
    lines = [f"### {db} – {time.strftime('%Y-%m-%d')}", "",
             f"Abschnitte {args.seconds:g} s, Datensätze: {len(args.records or [])} "
             f"{'(alle)' if not args.records_given else ''}, Laufzeit {dt_s:.0f} s", ""]
    if db == "qtdb":
        lines += ["| Engine | Wert | Aufnahmen mit Wert | Abweichung (Mittel) | mittlerer Fehler | Fehler > 40 ms |",
                  "|---|---|---|---|---|---|"]
        for k, s in stats.items():
            for key, label in (("qrs_ms", "QRS"), ("qt_ms", "QT"), ("pr_ms", "PR")):
                e, n = np.array(s.get(key, [])), len(s.get(f"{key}_n", []))
                if not n:
                    continue
                if not len(e):
                    lines.append(f"| {names[k]} | {label} | 0 / {n} | – | – | – |")
                    continue
                lines.append(f"| {names[k]} | {label} | {len(e)} / {n} | {e.mean():+.1f} ms | "
                             f"{np.abs(e).mean():.1f} ms | {int((np.abs(e) > 40).sum())} |")
        return "\n".join(lines) + "\n"
    if db == "mitdb":
        lines += ["| Engine | Abschnitte | Qualität ok | Schläge | Se | PPV |", "|---|---|---|---|---|---|"]
        for k, s in stats.items():
            lines.append(f"| {names[k]} | {s['segments']} | {_pct(s['quality_ok'], s['segments'])} | "
                         f"{s['tp'] + s['fn']} | {_pct(s['tp'], s['tp'] + s['fn'])} | {_pct(s['tp'], s['tp'] + s['fp'])} |")
    else:
        lines += ["| Engine | Abschnitte | verworfen (Qualität) | AF-Se | AF-Sp | PPV |", "|---|---|---|---|---|---|"]
        for k, s in stats.items():
            lines.append(f"| {names[k]} | {s['segments']} | {_pct(s['quality_rejected'], s['segments'])} | "
                         f"{_pct(s['tp'], s['tp'] + s['fn'])} | {_pct(s['tn'], s['tn'] + s['fp'])} | "
                         f"{_pct(s['tp'], s['tp'] + s['fp'])} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", choices=["mitdb", "afdb", "qtdb"], required=True)
    ap.add_argument("--records", nargs="*", help="Datensätze (Standard: alle)")
    ap.add_argument("--engine", action="append", help="Engine-Schlüssel (Standard: alle installierten)")
    ap.add_argument("--seconds", type=float, default=30.0, help="Abschnittslänge wie am Gerät")
    ap.add_argument("--stride", type=int, default=10, help="afdb: nur jeden n-ten Abschnitt (Laufzeit)")
    ap.add_argument("--markdown", type=Path, help="Ergebnis an diese Markdown-Datei anhängen")
    args = ap.parse_args()
    args.records_given = bool(args.records)
    engines = [registry.engine(k) for k in args.engine] if args.engine else registry.available_engines()
    t0 = time.time()
    if args.db == "mitdb":
        args.records = args.records or MITDB
        stats = validate_mitdb(engines, args.records, args.seconds)
    elif args.db == "qtdb":
        args.records = args.records or _wfdb().get_record_list("qtdb")
        stats = validate_qtdb(engines, args.records, args.seconds)
    else:
        args.records = args.records or AFDB
        stats = validate_afdb(engines, args.records, args.seconds, args.stride)
    text = report(args.db, stats, engines, args, time.time() - t0)
    print(text)
    if args.markdown:
        with args.markdown.open("a", encoding="utf-8") as f:
            f.write("\n" + text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
