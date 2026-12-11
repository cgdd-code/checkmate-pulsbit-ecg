"""Dialoge: Hinweis beim ersten Start, Auslesen, Analyse, Export, Personen, Einstellungen, Über."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths, Qt, QThread
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QGridLayout, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton,
    QProgressBar, QRadioButton, QSpinBox, QVBoxLayout, QWidget,
)

from .. import APP_NAME, PROJECT_URL, __version__
from ..archive import Archive
from ..dsp.filters import FilterSpec
from ..export import FORMATS
from . import texts
from .worker import AnalysisWorker, ReadWorker

DISCLAIMER_VERSION = "1"


def _desktop() -> Path:
    """Schreibtisch des Nutzers (unter Windows ggf. in OneDrive), sonst das Benutzerverzeichnis."""
    loc = QStandardPaths.writableLocation(QStandardPaths.DesktopLocation)
    return Path(loc) if loc else Path.home()


def ensure_disclaimer_accepted(parent: QWidget | None, settings: QSettings) -> bool:
    """Beim ersten Start (und bei geändertem Hinweistext) bestätigen lassen (docs/07 R-LEG-2)."""
    if settings.value("disclaimer_accepted") == DISCLAIMER_VERSION:
        return True
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Warning)
    box.setWindowTitle(APP_NAME)
    box.setText(f"<b>{texts.disclaimer()}</b>")
    box.setInformativeText(QMessageBox.tr(
        "This program is an experimental hobby project. It is not a medical device, is not certified and must not "
        "be used for diagnosis or treatment decisions. Device findings and any analyses are hints only. "
        "If you have symptoms, consult a doctor."))
    accept = box.addButton(QMessageBox.tr("I understand"), QMessageBox.AcceptRole)
    box.addButton(QMessageBox.tr("Quit"), QMessageBox.RejectRole)
    box.exec()
    if box.clickedButton() is accept:
        settings.setValue("disclaimer_accepted", DISCLAIMER_VERSION)
        return True
    return False


class ReadDialog(QDialog):
    """Fortschritt beim Auslesen; startet den Worker in einem Thread."""

    def __init__(self, parent, transport: str, known: dict[str, set[str]], set_clock: bool):
        super().__init__(parent)
        self.setWindowTitle(self.tr("Read device"))
        self.setMinimumSize(520, 320)
        self.result_data = None
        self.error: str | None = None
        lay = QVBoxLayout(self)
        hint = (self.tr("Connect the cable and switch on <b>USB mode</b> on the device. "
                        "The program waits until the device answers.")
                if transport == "usb" else
                self.tr("Switch on <b>Bluetooth</b> on the device. The program searches for “Pulsebit …”."))
        lbl = QLabel(hint)
        lbl.setWordWrap(True)
        lay.addWidget(lbl)
        self.log = QPlainTextEdit(readOnly=True)
        lay.addWidget(self.log)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.buttons.rejected.connect(self._cancel)
        lay.addWidget(self.buttons)

        self.thread = QThread(self)
        self.worker = ReadWorker(transport, known, set_clock)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self.log.appendPlainText)
        self.worker.finished.connect(self._done)
        self.worker.failed.connect(self._failed)
        self.thread.start()

    def _cancel(self) -> None:
        self.worker.cancel()
        self.log.appendPlainText(self.tr("Cancelling …"))

    def _stop_thread(self) -> None:
        self.thread.quit()
        self.thread.wait(5000)

    def _done(self, result) -> None:
        self.result_data = result
        self._stop_thread()
        self.accept()

    def _failed(self, msg: str) -> None:
        self.error = msg
        self._stop_thread()
        self.reject()

    def closeEvent(self, e) -> None:
        if self.thread.isRunning():
            self._cancel()
            e.ignore()
        else:
            super().closeEvent(e)


def auto_analyze(settings: QSettings) -> bool:
    return settings.value("auto_analyze", "true") in (True, "true")


class AnalysisDialog(QDialog):
    """Engines und Aufnahmen für die automatische Analyse wählen."""

    def __init__(self, parent, n_selected: int, n_shown: int, n_all: int):
        super().__init__(parent)
        from ..analysis import registry

        self.setWindowTitle(self.tr("Automatic analysis"))
        lay = QVBoxLayout(self)
        form = QFormLayout()
        eng_box = QWidget()
        el = QVBoxLayout(eng_box)
        el.setContentsMargins(0, 0, 0, 0)
        self.engine_boxes: list[tuple[str, QCheckBox]] = []
        t_missing = self.tr("not installed")
        for e in registry.engines():
            ok, reason = e.available()
            cb = QCheckBox(f"{e.name} {e.version}" + ("" if ok else f" – {t_missing}"))
            cb.setChecked(ok)
            cb.setEnabled(ok)
            if not ok:
                cb.setToolTip(reason)
            self.engine_boxes.append((e.key, cb))
            el.addWidget(cb)
        form.addRow(self.tr("Engines:"), eng_box)
        scope_box = QWidget()
        sl = QVBoxLayout(scope_box)
        sl.setContentsMargins(0, 0, 0, 0)
        self.scope = QButtonGroup(self)
        for i, (key, text, n) in enumerate((
            ("selected", self.tr("Selected recordings (%1)"), n_selected),
            ("shown", self.tr("All recordings in the list (%1)"), n_shown),
            ("all", self.tr("Entire archive (%1)"), n_all),
        )):
            rb = QRadioButton(text.replace("%1", str(n)))
            rb.setProperty("key", key)
            rb.setEnabled(n > 0)
            self.scope.addButton(rb, i)
            sl.addWidget(rb)
        (self.scope.button(0) if n_selected else self.scope.button(1) if n_shown else self.scope.button(2)).setChecked(True)
        form.addRow(self.tr("Recordings:"), scope_box)
        self.only_missing = QCheckBox(self.tr("Skip recordings that already have a result of this engine version"))
        self.only_missing.setChecked(True)
        form.addRow("", self.only_missing)
        lay.addLayout(form)
        note = QLabel(self.tr("Results are hints, not a diagnosis. They are stored in addition to the original "
                              "recording, together with engine name and version; the recording itself is not changed."))
        note.setWordWrap(True)
        lay.addWidget(note)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def engine_keys(self) -> list[str]:
        return [k for k, cb in self.engine_boxes if cb.isChecked()]

    def scope_key(self) -> str:
        return self.scope.checkedButton().property("key")


class AnalysisRunDialog(QDialog):
    """Fortschritt der Analyse. Liest die Aufnahmen im GUI-Thread, rechnet im Worker-Thread, speichert im GUI-Thread."""

    def __init__(self, parent, archive: Archive, uuids: list[str], engine_keys: list[str]):
        super().__init__(parent)
        from ..analysis import AnalysisInput

        self.archive = archive
        self.saved = 0
        self.errors: list[str] = []
        self.setWindowTitle(self.tr("Automatic analysis"))
        self.setMinimumSize(480, 240)
        lay = QVBoxLayout(self)
        self.bar = QProgressBar()
        lay.addWidget(self.bar)
        self.log = QPlainTextEdit(readOnly=True)
        lay.addWidget(self.log)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.buttons.rejected.connect(self._cancel)
        lay.addWidget(self.buttons)
        jobs = []
        for u in uuids:
            try:
                jobs.append((u, AnalysisInput.from_ecg(archive.ecg(u))))
            except Exception as e:  # noqa: BLE001
                self.errors.append(f"{u}: {e}")
        self.bar.setRange(0, max(1, len(jobs) * len(engine_keys)))
        self.thread = QThread(self)
        self.worker = AnalysisWorker(jobs, engine_keys)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self._progress)  # Methode (nicht Lambda): läuft im GUI-Thread
        self.worker.result.connect(self._store)
        self.worker.failed.connect(self._failed)
        self.worker.finished.connect(self._done)
        self.thread.start()

    def _progress(self, done: int, _total: int) -> None:
        self.bar.setValue(done)

    def _store(self, uuid: str, result) -> None:
        self.archive.save_analysis(uuid, result)
        self.saved += 1

    def _failed(self, uuid: str, engine: str, msg: str) -> None:
        self.errors.append(f"{engine}: {msg}")
        self.log.appendPlainText(f"{engine}: {msg}")

    def _cancel(self) -> None:
        self.worker.cancel()
        self.log.appendPlainText(self.tr("Cancelling …"))

    def _done(self) -> None:
        self.thread.quit()
        self.thread.wait(5000)
        if self.errors:
            self.log.appendPlainText(self.tr("%1 results stored.").replace("%1", str(self.saved)))
            self.buttons.rejected.disconnect()
            self.buttons.setStandardButtons(QDialogButtonBox.Close)
            self.buttons.rejected.connect(self.accept)
        else:
            self.accept()

    def closeEvent(self, e) -> None:
        if self.thread.isRunning():
            self._cancel()
            e.ignore()
        else:
            super().closeEvent(e)


class ExportDialog(QDialog):
    def __init__(self, parent, n_selected: int, n_shown: int, n_all: int, display_spec: FilterSpec):
        super().__init__(parent)
        self.setWindowTitle(self.tr("Export"))
        self.display_spec = display_spec
        lay = QVBoxLayout(self)
        form = QFormLayout()
        scope_box = QWidget()
        sl = QVBoxLayout(scope_box)
        sl.setContentsMargins(0, 0, 0, 0)
        self.scope = QButtonGroup(self)
        for i, (key, text, n) in enumerate((
            ("selected", self.tr("Selected recordings (%1)"), n_selected),
            ("shown", self.tr("All recordings in the list (%1)"), n_shown),
            ("all", self.tr("Entire archive (%1)"), n_all),
        )):
            rb = QRadioButton(text.replace("%1", str(n)))
            rb.setProperty("key", key)
            rb.setEnabled(n > 0)
            self.scope.addButton(rb, i)
            sl.addWidget(rb)
        (self.scope.button(0) if n_selected else self.scope.button(1) if n_shown else self.scope.button(2)).setChecked(True)
        form.addRow(self.tr("Recordings:"), scope_box)

        fmt_box = QWidget()
        fl = QHBoxLayout(fmt_box)
        fl.setContentsMargins(0, 0, 0, 0)
        names = {"original": self.tr("Original files"), "csv": "CSV", "json": "JSON", "edf": "EDF+", "wfdb": "WFDB"}
        self.fmt = {}
        for f in FORMATS:
            cb = QCheckBox(names[f])
            cb.setChecked(True)
            self.fmt[f] = cb
            fl.addWidget(cb)
        form.addRow(self.tr("Formats:"), fmt_box)

        self.use_filter = QCheckBox(self.tr("Apply display filter (%1)").replace("%1", texts.filter_text(display_spec)))
        self.use_filter.setEnabled(not display_spec.is_raw)
        form.addRow(self.tr("Signal:"), self.use_filter)
        self.with_analysis = QCheckBox(self.tr("Include stored automatic analysis (hints, R peaks)"))
        self.with_analysis.setChecked(True)
        form.addRow("", self.with_analysis)

        dir_box = QWidget()
        dl = QHBoxLayout(dir_box)
        dl.setContentsMargins(0, 0, 0, 0)
        self.target = QLineEdit(str(_desktop() / f"ecg-export-{dt.datetime.now():%Y%m%d-%H%M%S}"))
        browse = QPushButton(self.tr("Choose …"))
        browse.clicked.connect(self._browse)
        dl.addWidget(self.target, 1)
        dl.addWidget(browse)
        form.addRow(self.tr("Target folder:"), dir_box)
        lay.addLayout(form)
        note = QLabel(self.tr("Exports contain health data. Original files are never filtered."))
        note.setWordWrap(True)
        lay.addWidget(note)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _browse(self) -> None:
        d = QFileDialog.getExistingDirectory(self, self.tr("Target folder"), str(Path(self.target.text()).parent))
        if d:
            self.target.setText(str(Path(d) / Path(self.target.text()).name))

    def scope_key(self) -> str:
        return self.scope.checkedButton().property("key")

    def formats(self) -> list[str]:
        return [f for f, cb in self.fmt.items() if cb.isChecked()]

    def spec(self) -> FilterSpec:
        return self.display_spec if self.use_filter.isChecked() else FilterSpec()


class PersonsDialog(QDialog):
    """Personen anlegen und benennen (docs/07 R-PER-1)."""

    def __init__(self, parent, archive: Archive):
        super().__init__(parent)
        self.archive = archive
        self.setWindowTitle(self.tr("Persons"))
        self.setMinimumSize(420, 300)
        lay = QVBoxLayout(self)
        intro = QLabel(self.tr("Device users A and B are created automatically. Give them names here, "
                               "or keep the default names."))
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(lambda _: self._rename())
        lay.addWidget(self.list)
        row = QHBoxLayout()
        for text, fn in ((self.tr("Rename …"), self._rename), (self.tr("New person …"), self._new)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(self.accept)
        lay.addWidget(bb)
        self._load()

    def _load(self) -> None:
        self.list.clear()
        for p in self.archive.persons():
            n = len(self.archive.recordings(person_id=p.person_id))
            label = p.display_name or texts.person_default(p.default_label)
            extra = f"  ({texts.user_label(p.default_label)})" if p.default_label and p.display_name else ""
            count = self.tr("%n recording(s)", "", n)
            it = QListWidgetItem(f"{label}{extra} – {count}")
            it.setData(Qt.UserRole, p.person_id)
            self.list.addItem(it)

    def _rename(self) -> None:
        it = self.list.currentItem()
        if not it:
            return
        pid = it.data(Qt.UserRole)
        p = next(x for x in self.archive.persons() if x.person_id == pid)
        name, ok = QInputDialog.getText(self, self.tr("Rename"), self.tr("Name (empty = default name):"),
                                        text=p.display_name or "")
        if ok:
            self.archive.rename_person(pid, name.strip() or None)
            self._load()

    def _new(self) -> None:
        name, ok = QInputDialog.getText(self, self.tr("New person"), self.tr("Name:"))
        if ok and name.strip():
            self.archive.create_person(name.strip())
            self._load()


class ReportDialog(QDialog):
    """Berichtsvariante, Aufnahmen, Filter und Ziel-PDF wählen (docs/07 §3)."""

    def __init__(self, parent, n_selected: int, n_shown: int, n_all: int, display_spec: FilterSpec):
        super().__init__(parent)
        self.setWindowTitle(self.tr("Doctor's report (PDF)"))
        self.display_spec = display_spec
        lay = QVBoxLayout(self)
        form = QFormLayout()
        var_box = QWidget()
        vl = QVBoxLayout(var_box)
        vl.setContentsMargins(0, 0, 0, 0)
        self.variant = QButtonGroup(self)
        for i, (key, text) in enumerate((
            ("detailed", self.tr("Detailed: header and complete curve for each recording")),
            ("compact", self.tr("Compact: one line and the first 10 s per recording")),
            ("trend", self.tr("Trend: table of the device measurements")),
        )):
            rb = QRadioButton(text)
            rb.setProperty("key", key)
            self.variant.addButton(rb, i)
            vl.addWidget(rb)
        self.variant.button(0).setChecked(True)
        self.with_plots = QCheckBox(self.tr("Detailed: add a page with median beat and rhythm plots"))
        vl.addWidget(self.with_plots)
        self.add_trend = QCheckBox(self.tr("Append trend table"))
        vl.addWidget(self.add_trend)
        form.addRow(self.tr("Variant:"), var_box)

        scope_box = QWidget()
        sl = QVBoxLayout(scope_box)
        sl.setContentsMargins(0, 0, 0, 0)
        self.scope = QButtonGroup(self)
        for i, (key, text, n) in enumerate((
            ("selected", self.tr("Selected recordings (%1)"), n_selected),
            ("shown", self.tr("All recordings in the list (%1)"), n_shown),
            ("all", self.tr("Entire archive (%1)"), n_all),
        )):
            rb = QRadioButton(text.replace("%1", str(n)))
            rb.setProperty("key", key)
            rb.setEnabled(n > 0)
            self.scope.addButton(rb, i)
            sl.addWidget(rb)
        (self.scope.button(0) if n_selected else self.scope.button(1) if n_shown else self.scope.button(2)).setChecked(True)
        form.addRow(self.tr("Recordings:"), scope_box)

        self.use_filter = QCheckBox(self.tr("Apply display filter (%1)").replace("%1", texts.filter_text(display_spec)))
        self.use_filter.setEnabled(not display_spec.is_raw)
        form.addRow(self.tr("Signal:"), self.use_filter)
        self.with_analysis = QCheckBox(self.tr("Include stored automatic analysis and R-peak marks (hints)"))
        self.with_analysis.setChecked(True)
        form.addRow("", self.with_analysis)

        file_box = QWidget()
        fl = QHBoxLayout(file_box)
        fl.setContentsMargins(0, 0, 0, 0)
        self.target = QLineEdit(str(_desktop() / f"ecg-report-{dt.datetime.now():%Y%m%d-%H%M%S}.pdf"))
        browse = QPushButton(self.tr("Choose …"))
        browse.clicked.connect(self._browse)
        fl.addWidget(self.target, 1)
        fl.addWidget(browse)
        form.addRow(self.tr("PDF file:"), file_box)
        self.open_after = QCheckBox(self.tr("Open after creating"))
        self.open_after.setChecked(True)
        form.addRow("", self.open_after)
        lay.addLayout(form)
        note = QLabel(self.tr("Every page carries the notice that this is experimental software and not a medical "
                              "device. Device findings are automatic and not a diagnosis."))
        note.setWordWrap(True)
        lay.addWidget(note)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _browse(self) -> None:
        f, _ = QFileDialog.getSaveFileName(self, self.tr("PDF file"), self.target.text(), "PDF (*.pdf)")
        if f:
            self.target.setText(f if f.lower().endswith(".pdf") else f + ".pdf")

    def variant_key(self) -> str:
        return self.variant.checkedButton().property("key")

    def scope_key(self) -> str:
        return self.scope.checkedButton().property("key")

    def spec(self) -> FilterSpec:
        return self.display_spec if self.use_filter.isChecked() else FilterSpec()


class SettingsDialog(QDialog):
    def __init__(self, parent, archive: Archive, settings: QSettings):
        super().__init__(parent)
        self.archive, self.settings = archive, settings
        self.setWindowTitle(self.tr("Settings"))
        form = QFormLayout(self)
        self.backups = QSpinBox()
        self.backups.setRange(0, 200)
        self.backups.setValue(int(archive.setting("backup_keep", "10")))
        self.backups.setSuffix(self.tr(" backups"))
        form.addRow(self.tr("Database backups kept (one per start):"), self.backups)
        self.lang = QComboBox()
        for key, label in (("", self.tr("System language")), ("de", "Deutsch"), ("en", "English")):
            self.lang.addItem(label, key)
        self.lang.setCurrentIndex(max(0, self.lang.findData(settings.value("language", ""))))
        form.addRow(self.tr("Language (after restart):"), self.lang)
        self.auto = QCheckBox(self.tr("Analyse new recordings automatically after reading (hints only)"))
        self.auto.setChecked(auto_analyze(settings))
        form.addRow(self.tr("Automatic analysis:"), self.auto)
        form.addRow(self.tr("Archive folder:"), QLabel(str(archive.dir)))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._save)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def _save(self) -> None:
        self.archive.set_setting("backup_keep", str(self.backups.value()))
        self.settings.setValue("language", self.lang.currentData())
        self.settings.setValue("auto_analyze", "true" if self.auto.isChecked() else "false")
        self.accept()


def notices_path() -> Path | None:
    """THIRD_PARTY_NOTICES.md: im gebauten Programm neben den Programmdateien, in der Entwicklung im Repository."""
    import sys

    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[3]))
    p = (base / "THIRD_PARTY_NOTICES.md").resolve()
    return p if p.exists() else None


def about_html() -> str:
    from PySide6.QtCore import QCoreApplication, QUrl

    from ..analysis import registry

    what = QMessageBox.tr("Reads, archives and displays single-lead ECGs of a Checkme Plus device.")
    lic = QMessageBox.tr("License: GNU General Public License v3.0 or later.")
    device = QMessageBox.tr("For the device “Checkme Plus” (USB device type 53 / Bluetooth name “Pulsebit ####”). "
                            "Other models are not supported.")
    t_engines = QCoreApplication.translate("About", "Analysis engines (hints, not a diagnosis)")
    t_own = QCoreApplication.translate("About", "own engine of this project")
    t_missing = QCoreApplication.translate("About", "not installed")
    t_third = QCoreApplication.translate(
        "About", "Independent open-source project, used unchanged. This project has no affiliation with its authors; "
                 "they have not reviewed or endorsed it.")
    t_license = QCoreApplication.translate("About", "License: %1")
    t_cite = QCoreApplication.translate("About", "Reference: %1")
    t_other = QCoreApplication.translate(
        "About", "Further open-source components: Qt for Python / PySide6 (LGPL-3.0), NumPy and SciPy (BSD), "
                 "bleak (MIT), hidapi (BSD-style); with NeuroKit2 also pandas, scikit-learn, PyWavelets and matplotlib.")
    t_notices = QCoreApplication.translate("About", "License texts of all components: %1")
    t_help = QCoreApplication.translate("About", "User guide: toolbar “Help” or F1.")
    t_vibe = QCoreApplication.translate(
        "About", "Made by “vibe coding”: program code, documentation, drawings and icon were written largely by an AI "
                 "coding assistant (Claude Code by Anthropic), guided by a human who set the goals and tested the "
                 "program on the real device. It is covered by automated tests but may contain errors – another "
                 "reason why its results are hints only.")
    items = []
    for e in registry.engines():
        ok, _ = e.available()
        version = e.version if ok else t_missing
        if not e.third_party:
            items.append(f"<li><b>{e.name} {version}</b> – {t_own}</li>")
            continue
        items.append(
            f"<li><b>{e.name}</b> {version} – {e.copyright}<br>{t_license.replace('%1', e.license)} · "
            f"<a href='{e.url}'>{e.url}</a><br><small>{t_third}<br>{t_cite.replace('%1', e.citation)}</small></li>")
    np_ = notices_path()
    notices = (t_notices.replace("%1", f"<a href='{QUrl.fromLocalFile(str(np_)).toString()}'>THIRD_PARTY_NOTICES.md</a>")
               if np_ else t_notices.replace("%1", "THIRD_PARTY_NOTICES.md"))
    return (
        f"<h3>{APP_NAME} {__version__}</h3>"
        f"<p><b>{texts.disclaimer()}</b></p>"
        f"<p>{what}</p>"
        f"<p>{device}</p>"
        f"<p>{t_help}</p>"
        f"<p><i>{t_vibe}</i></p>"
        f"<p><b>{t_engines}</b></p><ul>{''.join(items)}</ul>"
        f"<p><small>{t_other}<br>{notices}</small></p>"
        f"<p><small>{texts.trademark()}</small></p>"
        f"<p><a href='{PROJECT_URL}'>{PROJECT_URL}</a></p>"
        f"<p>{lic}</p>"
    )


def show_about(parent) -> None:
    QMessageBox.about(parent, QMessageBox.tr("About %1").replace("%1", APP_NAME), about_html())


class NoteDialog(QDialog):
    """Notiz und Symptom-Schlagworte zu einer Aufnahme (für Bericht, Export und Filter)."""

    def __init__(self, parent, title: str, note):
        super().__init__(parent)
        from ..archive.store import NOTE_TAGS

        self.setWindowTitle(self.tr("Note – %1").replace("%1", title))
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(self.tr("Symptoms and situation:")))
        grid = QGridLayout()
        self.boxes: dict[str, QCheckBox] = {}
        for i, key in enumerate(NOTE_TAGS):
            cb = QCheckBox(texts.note_tag_text(key))
            cb.setChecked(key in note.tags)
            self.boxes[key] = cb
            grid.addWidget(cb, i // 3, i % 3)
        lay.addLayout(grid)
        lay.addWidget(QLabel(self.tr("Note (free text, e.g. activity, medication, how you felt):")))
        self.text = QPlainTextEdit(note.text)
        self.text.setMinimumHeight(90)
        lay.addWidget(self.text)
        hint = QLabel(self.tr("The note appears in the list, in reports and exports, and can be used as a filter."))
        hint.setWordWrap(True)
        lay.addWidget(hint)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def values(self) -> tuple[str, list[str]]:
        return self.text.toPlainText(), [k for k, cb in self.boxes.items() if cb.isChecked()]

