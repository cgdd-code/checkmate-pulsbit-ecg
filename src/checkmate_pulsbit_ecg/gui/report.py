"""PDF-Arztberichte (docs/07 §3, R-REP-1…3).

Varianten:
- ``detailed``: je Aufnahme Kopf (Zeitstempel, Person, Gerät, Ableitung, Messwerte, Gerätebefund, Filter, Programm)
  und die ganze Kurve in 10-s-Zeilen, bei Bedarf über mehrere Seiten (30 s = 3 Zeilen, 5 min = 30 Zeilen).
- ``compact``: je Aufnahme eine Kopfzeile und die ersten 10 s, mehrere Aufnahmen pro Seite.
- ``trend``: Tabelle der Messwerte aller gewählten Aufnahmen.
Optional die gespeicherten Ergebnisse der automatischen Analyse (Hinweis, keine Diagnose, mit Engine und Version) und
die R-Zacken-Markierungen der ersten Engine.
A4 quer, Papier im Originalmaßstab (Standard 25 mm/s und 10 mm/mV, wählbar über ``paper.Scale``). Jede Seite trägt den Hinweis „kein Medizinprodukt“.
Benötigt eine QGuiApplication (Schriften); Texte über die aktive Qt-Übersetzung.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PySide6.QtCore import QCoreApplication, QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen

from .. import APP_NAME, PROJECT_URL, __version__
from ..archive import Archive
from ..device import formats
from ..dsp.filters import FilterSpec, apply
from . import paper, plots, texts

VARIANTS = ("detailed", "compact", "trend")

PAGE_W, PAGE_H = 297.0, 210.0
M_L, M_R, M_T, M_B = 14.0, 12.0, 10.0, 9.0
FOOTER_H = 9.0
ROW_H = 25.0
CONTENT_W = PAGE_W - M_L - M_R


def _lbl(key: str) -> str:
    """Beschriftungen, die in f-Strings stehen (pyside6-lupdate findet Aufrufe in f-Strings nicht)."""
    return {
        "Auto": QCoreApplication.translate("Report", "automatic analysis (hint)"),
        "Device": QCoreApplication.translate("Report", "Device"),
        "HR": QCoreApplication.translate("Report", "HR"),
        "Note": QCoreApplication.translate("Report", "Note"),
        "Person": QCoreApplication.translate("Report", "Person"),
        "Signal": QCoreApplication.translate("Report", "Signal"),
        "device local time": QCoreApplication.translate("Report", "device local time"),
        "device user": QCoreApplication.translate("Report", "device user"),
    }[key]


@dataclass
class _Rec:
    row: dict
    ecg: formats.EcgFile
    mv: object
    device: dict
    person: str
    analyses: list = field(default_factory=list)  # AnalysisResult, Reihenfolge der Registry
    note: object = None  # Notiz des Nutzers (archive.store.Note) oder None

    @property
    def beats(self):
        return self.analyses[0].beats if self.analyses else None


class _Doc:
    def __init__(self, path: Path, title: str):
        self.writer = QPdfWriter(str(path))
        self.writer.setPageSize(QPageSize(QPageSize.A4))
        self.writer.setPageOrientation(QPageLayout.Landscape)
        self.writer.setPageMargins(QMarginsF(0, 0, 0, 0))
        self.writer.setResolution(300)
        self.writer.setTitle(title)
        self.writer.setCreator(f"{APP_NAME} {__version__}")
        self.p = QPainter(self.writer)
        self.k = self.writer.resolution() / 25.4
        self.page = 1
        self.created = dt.datetime.now()
        self.scale = paper.DEFAULT_SCALE
        self.footer()

    # --- Grundfunktionen (Positionen in mm, Schrift in pt) -------------------------------------------

    def font(self, pt: float, bold: bool = False) -> QFont:
        f = QFont()
        f.setPointSizeF(pt)
        f.setBold(bold)
        return f

    def text(self, x, y, w, s, pt=8.5, bold=False, align=Qt.AlignLeft, color=QColor(0, 0, 0)) -> float:
        """Text mit Umbruch in einem mm-Rechteck; gibt die Höhe in mm zurück."""
        f = self.font(pt, bold)
        fm = QFontMetricsF(f, self.writer)
        flags = int(align | Qt.AlignTop | Qt.TextWordWrap)
        r = fm.boundingRect(QRectF(0, 0, w * self.k, 1e6), flags, s)
        self.p.setFont(f)
        self.p.setPen(color)
        self.p.drawText(QRectF(x * self.k, y * self.k, w * self.k, r.height() + 2), flags, s)
        return r.height() / self.k

    def line(self, x0, y0, x1, y1, width_mm=0.2, color=QColor(0, 0, 0)) -> None:
        pen = QPen(color)
        pen.setWidthF(width_mm * self.k)
        self.p.setPen(pen)
        self.p.drawLine(QPointF(x0 * self.k, y0 * self.k), QPointF(x1 * self.k, y1 * self.k))

    @property
    def row_h(self) -> float:
        return self.scale.row_height(ROW_H)

    def strips(self, x, y, mv, fs, first_row, rows, beats=None) -> None:
        self.p.save()
        self.p.scale(self.k, self.k)
        paper.paint_strips(self.p, QPointF(x, y), mv, fs, row_height_mm=self.row_h, first_row=first_row, rows=rows,
                           screen=False, beats=None if beats is None else np.asarray(beats), scale=self.scale)
        self.p.restore()

    @property
    def bottom(self) -> float:
        return PAGE_H - M_B - FOOTER_H

    def footer(self) -> None:
        y = PAGE_H - M_B - FOOTER_H + 2
        self.line(M_L, y, PAGE_W - M_R, y, 0.15, QColor(120, 120, 120))
        self.text(M_L, y + 1, CONTENT_W * 0.6, texts.disclaimer(), 8, bold=True, color=QColor(150, 20, 20))
        right = f"{APP_NAME} {__version__} · {PROJECT_URL} · " + QCoreApplication.translate("Report", "Page %1").replace("%1", str(self.page))
        self.text(M_L + CONTENT_W * 0.4, y + 1, CONTENT_W * 0.6, right, 7.5, align=Qt.AlignRight,
                  color=QColor(90, 90, 90))

    def new_page(self) -> float:
        self.writer.newPage()
        self.page += 1
        self.footer()
        return M_T

    def finish(self) -> None:
        self.p.end()


# =========================================================================== Bausteine


def _fmt_dt(iso: str) -> str:
    return dt.datetime.fromisoformat(iso).strftime("%Y-%m-%d %H:%M:%S")


def _measurements(e: formats.EcgFile) -> str:
    if e.diagnosis.poor_signal:
        return QCoreApplication.translate("Report", "no measurements (poor signal)")
    return (f"{_lbl('HR')} {e.hr}/min · QRS {e.qrs_ms} ms · QT {e.qt_ms} ms · QTc {e.qtc_ms} ms · "
            f"ST {e.st_mv:+.2f} mV · PVCs {e.pvcs}")


def _finding(e: formats.EcgFile) -> str:
    return ", ".join(texts.diagnosis_text(f) for f in e.diagnosis.flags)


def _lead(e: formats.EcgFile) -> str:
    m = e.measure_mode
    return f"{m.lead}, {texts.electrodes_text(m.electrodes)} ({texts.placement_text(m.placement)})"


def _device(r: _Rec) -> str:
    d = r.device
    return QCoreApplication.translate("Report", "Checkme Plus · SN %1 · firmware %2").replace("%1", d["serial"]).replace("%2", d["firmware"] or "?")


def _analysis_lines(r: _Rec) -> str:
    """Je Engine eine Zeile: Name, Version, Hinweise, wichtigste Kennzahlen."""
    t_marked = QCoreApplication.translate("Report", "R peaks marked")
    t_beats = QCoreApplication.translate("Report", "%1 beats")
    out = []
    for i, a in enumerate(r.analyses):
        m = a.metrics
        vals = [t_beats.replace("%1", str(m.get("n_beats", 0)))]
        for key, label, unit in (("hr_bpm", "HR", "/min"), ("rmssd_ms", "RMSSD", " ms"), ("qrs_ms", "QRS", " ms"),
                                 ("qt_ms", "QT", " ms")):
            if m.get(key) is not None:
                vals.append(f"{label} {m[key]:.0f}{unit}")
        mark = f" ({t_marked})" if i == 0 and r.beats else ""
        out.append(f"{a.engine_name} {a.engine_version}{mark}: {texts.hints_summary(a)} · " + " · ".join(vals))
    return "\n".join(out)


def _signal_text(doc: _Doc, spec: FilterSpec) -> str:
    s = f"{texts.filter_text(spec)} · {doc.scale.text()}"
    if doc.scale.invert:
        s += " · " + QCoreApplication.translate("Report", "inverted")
    return s


def _record_header(doc: _Doc, y: float, r: _Rec, spec: FilterSpec, title: str) -> float:
    e = r.ecg
    doc.text(M_L, y, CONTENT_W * 0.7, f"{title} – {r.person}", 14, bold=True)
    doc.text(M_L + CONTENT_W * 0.7, y + 1.5, CONTENT_W * 0.3, QCoreApplication.translate("Report", "Created: %1").replace(
        "%1", doc.created.strftime("%Y-%m-%d %H:%M")), 8, align=Qt.AlignRight)
    y += 8
    slot = texts.user_label(formats.USER_SLOT_NAMES.get(r.row["device_user_slot"]))
    cols = [
        [(QCoreApplication.translate("Report", "Recorded"), f"{_fmt_dt(r.row['recorded_at_local'])} ({_lbl('device local time')})"),
         (QCoreApplication.translate("Report", "Duration"), f"{e.duration_s:.1f} s"),
         (QCoreApplication.translate("Report", "Person"), f"{r.person} ({_lbl('device user')}: {slot})"),
         (QCoreApplication.translate("Report", "Lead"), _lead(e))]
        + ([(QCoreApplication.translate("Report", "Note / symptoms"), texts.note_text(r.note))] if r.note else []),
        [(QCoreApplication.translate("Report", "Device measurements"), _measurements(e)),
         (QCoreApplication.translate("Report", "Device finding (automatic, not a diagnosis)"), _finding(e))]
        + ([(QCoreApplication.translate("Report", "Notes"), "; ".join(texts.warning_text(w) for w in e.plausibility_warnings()))]
           if e.plausibility_warnings() else [])
        + ([(texts.analysis_title(), _analysis_lines(r))] if r.analyses else []),
        [(QCoreApplication.translate("Report", "Device"), _device(r)),
         (QCoreApplication.translate("Report", "Signal"), _signal_text(doc, spec)),
         (QCoreApplication.translate("Report", "Program"), f"{APP_NAME} {__version__}"),
         (QCoreApplication.translate("Report", "Project"), PROJECT_URL)],
    ]
    widths = (0.34, 0.36, 0.30)
    x = M_L
    heights = []
    for col, wf in zip(cols, widths):
        w = CONTENT_W * wf - 3
        yy = y
        for key, val in col:
            yy += doc.text(x, yy, w, key, 7, color=QColor(110, 110, 110))
            yy += doc.text(x, yy, w, val, 8.5, bold=key == QCoreApplication.translate("Report", "Device finding (automatic, not a diagnosis)")) + 1.2
        heights.append(yy - y)
        x += CONTENT_W * wf
    y += max(heights) + 1
    doc.line(M_L, y, PAGE_W - M_R, y, 0.2)
    return y + 2


def _detailed(doc: _Doc, recs: list[_Rec], spec: FilterSpec, first: bool, with_plots: bool = False) -> None:
    y = M_T
    for i, r in enumerate(recs):
        if i or not first:
            y = doc.new_page()
        y = _record_header(doc, y, r, spec, QCoreApplication.translate("Report", "ECG report"))
        total = paper.row_count(len(r.mv), r.ecg.sample_rate_hz, doc.scale.row_seconds)
        done = 0
        while done < total:
            fit = max(1, int((doc.bottom - y) // doc.row_h))
            n = min(fit, total - done)
            doc.strips(M_L, y, r.mv, r.ecg.sample_rate_hz, done, n, r.beats)
            done += n
            if done < total:
                y = doc.new_page()
                cont = QCoreApplication.translate("Report", "%1 – %2 (continued)").replace("%1", _fmt_dt(r.row["recorded_at_local"])).replace(
                    "%2", r.person)
                y += doc.text(M_L, y, CONTENT_W, cont, 9, bold=True) + 2
        if with_plots and r.analyses and r.beats is not None and len(r.beats) >= 3:
            _plots_page(doc, r)


def _plots_page(doc: _Doc, r: _Rec) -> None:
    """Seite „Mittelwertschlag und Rhythmus“ zu einer Aufnahme (aus den R-Zacken der ersten Engine)."""
    from ..dsp import beats as beatmod

    fs = r.ecg.sample_rate_hz
    a = r.analyses[0]
    y = doc.new_page()
    title = QCoreApplication.translate("Report", "Median beat and rhythm – %1 – %2").replace(
        "%1", _fmt_dt(r.row["recorded_at_local"])).replace("%2", r.person)
    y += doc.text(M_L, y, CONTENT_W, title, 12, bold=True) + 1
    note = QCoreApplication.translate(
        "Report", "From the R peaks of %1 (automatic analysis – hint, not a diagnosis). Median beat: 1 small box = "
                  "40 ms × 0.1 mV; premature beats orange.").replace("%1", f"{a.engine_name} {a.engine_version}")
    y += doc.text(M_L, y, CONTENT_W, note, 8, color=QColor(90, 90, 90)) + 2
    sign = -1.0 if doc.scale.invert else 1.0
    bs = beatmod.beat_matrix(sign * np.asarray(r.mv), fs, a.beats)
    waves_ms = beatmod.wave_offsets_ms(a.waves, a.beats, fs)
    t_s, rr = beatmod.rr_series(a.beats, fs)
    prem = beatmod.premature_mask(a.beats, fs)
    prem_rr = prem[1:] if len(prem) > 1 else prem
    h1 = (doc.bottom - y) * 0.58
    h2 = doc.bottom - y - h1 - 4
    doc.p.save()
    doc.p.scale(doc.k, doc.k)
    plots.paint_median_beat(doc.p, QRectF(M_L, y, 150, h1), bs, False, waves_ms)
    plots.paint_poincare(doc.p, QRectF(M_L + 160, y, CONTENT_W - 160, h1), rr, prem_rr, False)
    y2 = y + h1 + 4
    plots.paint_tachogram(doc.p, QRectF(M_L, y2, CONTENT_W * 0.66, h2), t_s, rr, prem_rr, False)
    plots.paint_rr_histogram(doc.p, QRectF(M_L + CONTENT_W * 0.68, y2, CONTENT_W * 0.32, h2), rr, False)
    doc.p.restore()


def _overview_header(doc: _Doc, y: float, recs: list[_Rec], spec: FilterSpec, title: str) -> float:
    doc.text(M_L, y, CONTENT_W * 0.7, title, 14, bold=True)
    doc.text(M_L + CONTENT_W * 0.7, y + 1.5, CONTENT_W * 0.3, QCoreApplication.translate("Report", "Created: %1").replace(
        "%1", doc.created.strftime("%Y-%m-%d %H:%M")), 8, align=Qt.AlignRight)
    y += 8
    persons = sorted({r.person for r in recs})
    first, last = recs[0].row["recorded_at_local"], recs[-1].row["recorded_at_local"]
    devices = sorted({_device(r) for r in recs})
    lines = [
        f"{_lbl('Person')}: {', '.join(persons)}",
        QCoreApplication.translate("Report", "%1 recordings from %2 to %3").replace("%1", str(len(recs))).replace("%2", _fmt_dt(first)).replace(
            "%3", _fmt_dt(last)),
        f"{_lbl('Device')}: {'; '.join(devices)}",
        f"{_lbl('Signal')}: {_signal_text(doc, spec)} · {APP_NAME} {__version__} · {PROJECT_URL}",
    ]
    for s in lines:
        y += doc.text(M_L, y, CONTENT_W, s, 8.5) + 0.5
    doc.line(M_L, y + 1, PAGE_W - M_R, y + 1, 0.2)
    return y + 3


def _compact(doc: _Doc, recs: list[_Rec], spec: FilterSpec, first: bool) -> None:
    y = M_T if first else doc.new_page()
    y = _overview_header(doc, y, recs, spec, QCoreApplication.translate("Report", "ECG overview"))
    fs_rows = 1
    for r in recs:
        block = 6 + doc.row_h * fs_rows + 3
        if y + block > doc.bottom:
            y = doc.new_page()
        e = r.ecg
        head = (f"{_fmt_dt(r.row['recorded_at_local'])} · {r.person} · {e.duration_s:.0f} s · {e.measure_mode.lead} "
                f"({texts.electrodes_text(e.measure_mode.electrodes)}) · "
                + (f"{_lbl('HR')} {e.hr}/min · " if not e.diagnosis.poor_signal else "") + _finding(e))
        if r.analyses:
            head += f" · {_lbl('Auto')}: {texts.hints_summary(r.analyses[0])}"
        if r.note:
            head += f" · {_lbl('Note')}: {texts.note_text(r.note)}"
        y += doc.text(M_L, y, CONTENT_W, head, 8.5, bold=True) + 0.5
        doc.strips(M_L, y, r.mv, e.sample_rate_hz, 0, fs_rows, r.beats)
        y += doc.row_h * fs_rows + 3


def _trend(doc: _Doc, recs: list[_Rec], spec: FilterSpec, first: bool) -> None:
    y = M_T if first else doc.new_page()
    y = _overview_header(doc, y, recs, spec, QCoreApplication.translate("Report", "ECG measurements over time"))
    if len(recs) >= 2:  # Verlaufsdiagramme vor der Tabelle
        from .trend import paint_trends, summary_text, trend_data

        d = trend_data(doc.archive, [r.row for r in recs])
        y += doc.text(M_L, y, CONTENT_W, summary_text(d), 8.5) + 1
        doc.p.save()
        doc.p.scale(doc.k, doc.k)
        paint_trends(doc.p, QRectF(M_L, y, CONTENT_W, 98), d, False, columns=3)
        doc.p.restore()
        y += 100
        y += doc.text(M_L, y, CONTENT_W, QCoreApplication.translate(
            "Report", "Red: analysis hint or device finding not regular · ring: note/symptom. Hint, not a diagnosis."),
            7.5, color=QColor(90, 90, 90)) + 2
        if y + 20 > doc.bottom:
            y = doc.new_page()
    cols = [(QCoreApplication.translate("Report", "Date / time"), 34), (QCoreApplication.translate("Report", "Person"), 34), (QCoreApplication.translate("Report", "Duration"), 14), (QCoreApplication.translate("Report", "Lead"), 20),
            (QCoreApplication.translate("Report", "HR"), 12), ("QRS", 12), ("QT", 12), ("QTc", 12), ("ST mV", 14), ("PVCs", 11),
            (QCoreApplication.translate("Report", "Device finding"), (CONTENT_W - 175) / 2),
            (QCoreApplication.translate("Report", "Automatic analysis (hint)"), (CONTENT_W - 175) / 2)]

    def header(y):
        x = M_L
        for name, w in cols:
            doc.text(x, y, w - 1, name, 7.5, bold=True)
            x += w
        doc.line(M_L, y + 5, PAGE_W - M_R, y + 5, 0.2)
        return y + 6

    y = header(y)
    for r in recs:
        e = r.ecg
        poor = e.diagnosis.poor_signal
        vals = [_fmt_dt(r.row["recorded_at_local"]), r.person, f"{e.duration_s:.0f} s", e.measure_mode.lead,
                "–" if poor else str(e.hr), "–" if poor else str(e.qrs_ms), "–" if poor else str(e.qt_ms),
                "–" if poor else str(e.qtc_ms), "–" if poor else f"{e.st_mv:+.2f}", "–" if poor else str(e.pvcs),
                _finding(e), texts.hints_summary(r.analyses[0]) if r.analyses else "–"]
        if y + 6 > doc.bottom:
            y = header(doc.new_page())
        x, h = M_L, 0.0
        for (name, w), v in zip(cols, vals):
            h = max(h, doc.text(x, y, w - 1, v, 8, color=QColor(170, 30, 30) if (
                name == QCoreApplication.translate("Report", "Device finding") and not e.diagnosis.regular) else QColor(0, 0, 0)))
            x += w
        y += h + 1
        doc.line(M_L, y, PAGE_W - M_R, y, 0.08, QColor(180, 180, 180))
        y += 1


# =========================================================================== Einstieg


def create_report(
    archive: Archive,
    record_uuids: list[str],
    path: str | Path,
    variant: str = "detailed",
    spec: FilterSpec | None = None,
    add_trend: bool = False,
    include_analysis: bool = True,
    scale: paper.Scale | None = None,
    with_plots: bool = False,
) -> Path:
    if variant not in VARIANTS:
        raise ValueError(f"Unbekannte Berichtsvariante: {variant}")
    if not record_uuids:
        raise ValueError("Keine Aufnahmen ausgewählt")
    spec = spec or FilterSpec()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    persons = {p.person_id: p.display_name or texts.person_default(p.default_label) for p in archive.persons()}
    devices = {r["device_id"]: dict(r) for r in archive.db.execute("SELECT * FROM device")}
    order = []
    if include_analysis:
        from ..analysis import registry

        order = [x.key for x in registry.engines()]
    recs = []
    for row in archive.recordings(uuids=record_uuids):
        e = archive.ecg(row["record_uuid"])
        found = archive.latest_analyses(row["record_uuid"]) if include_analysis else {}
        analyses = sorted(found.values(), key=lambda a: order.index(a.engine) if a.engine in order else len(order))
        recs.append(_Rec(dict(row), e, apply(e.millivolts, e.sample_rate_hz, spec), devices[row["device_id"]],
                         persons.get(row["person_id"], QCoreApplication.translate("Report", "(not assigned)")),
                         analyses, archive.note(row["record_uuid"]) or None))
    titles = {"detailed": QCoreApplication.translate("Report", "ECG report"), "compact": QCoreApplication.translate("Report", "ECG overview"), "trend": QCoreApplication.translate("Report", "ECG measurements over time")}
    doc = _Doc(path, f"{titles[variant]} – {APP_NAME}")
    doc.scale = scale or paper.DEFAULT_SCALE
    doc.archive = archive
    try:
        if variant == "detailed":
            _detailed(doc, recs, spec, True, with_plots)
        else:
            {"compact": _compact, "trend": _trend}[variant](doc, recs, spec, True)
        if add_trend and variant != "trend":
            _trend(doc, recs, spec, False)
    finally:
        doc.finish()
    return path
