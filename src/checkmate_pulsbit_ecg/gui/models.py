"""Tabellenmodell der Aufnahmen."""

from __future__ import annotations

import datetime as dt

from PySide6.QtCore import QAbstractTableModel, QCoreApplication, QModelIndex, Qt
from PySide6.QtGui import QColor

from ..device import formats
from . import texts


class RecordingModel(QAbstractTableModel):
    COLUMNS = ("time", "duration", "person", "slot", "hr", "lead", "electrodes", "diagnosis", "note")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows: list[dict] = []
        self.persons: dict[int, str] = {}
        self.notes: dict = {}  # record_uuid -> Note

    def headers(self) -> list[str]:
        return [
            QCoreApplication.translate("RecordingModel", "Date / time"),
            QCoreApplication.translate("RecordingModel", "Duration"),
            QCoreApplication.translate("RecordingModel", "Person"),
            QCoreApplication.translate("RecordingModel", "Device user"),
            QCoreApplication.translate("RecordingModel", "HR"),
            QCoreApplication.translate("RecordingModel", "Lead"),
            QCoreApplication.translate("RecordingModel", "Electrodes"),
            QCoreApplication.translate("RecordingModel", "Device finding"),
            QCoreApplication.translate("RecordingModel", "Note"),
        ]

    def set_rows(self, rows, persons: dict[int, str], notes: dict | None = None) -> None:
        self.beginResetModel()
        self.rows = [dict(r) for r in rows]
        self.persons = persons
        self.notes = notes or {}
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.headers()[section]
        return None

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        r = self.rows[index.row()]
        col = self.COLUMNS[index.column()]
        diag = formats.DeviceDiagnosis(r["diagnosis"])
        if role == Qt.DisplayRole:
            if col == "time":
                return dt.datetime.fromisoformat(r["recorded_at_local"]).strftime("%Y-%m-%d %H:%M:%S")
            if col == "duration":
                s = round(r["n_samples"] / r["sample_rate_hz"])
                return f"{s // 60}:{s % 60:02d}"
            if col == "person":
                return self.persons.get(r["person_id"], QCoreApplication.translate("RecordingModel", "(not assigned)"))
            if col == "slot":
                return texts.user_label(formats.USER_SLOT_NAMES.get(r["device_user_slot"]))
            if col == "hr":
                return "–" if diag.poor_signal else str(r["hr"])
            if col == "lead":
                return formats.measure_mode(r["measure_mode"]).lead
            if col == "electrodes":
                return texts.electrodes_text(formats.measure_mode(r["measure_mode"]).electrodes)
            if col == "diagnosis":
                return ", ".join(texts.diagnosis_text(f) for f in diag.flags)
            if col == "note":
                note = self.notes.get(r["record_uuid"])
                return texts.note_text(note) if note else ""
        if role == Qt.ToolTipRole and col == "note" and self.notes.get(r["record_uuid"]):
            return texts.note_text(self.notes[r["record_uuid"]])
        if role == Qt.ForegroundRole and col == "diagnosis" and not diag.regular:
            return QColor(170, 30, 30)
        if role == Qt.ForegroundRole and col == "person" and r["person_id"] is None:
            return QColor(130, 130, 130)
        if role == Qt.TextAlignmentRole and col in ("hr", "duration"):
            return int(Qt.AlignRight | Qt.AlignVCenter)
        return None

    def uuid_at(self, row: int) -> str:
        return self.rows[row]["record_uuid"]
