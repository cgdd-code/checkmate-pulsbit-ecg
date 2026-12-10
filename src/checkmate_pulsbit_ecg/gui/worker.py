"""Auslesen im Hintergrund-Thread. Das Archiv (SQLite) bleibt im GUI-Thread; der Worker liefert nur das DownloadResult."""

from __future__ import annotations

import asyncio
import threading

from PySide6.QtCore import QObject, Signal, Slot

from ..device.link import BleLink, UsbLink
from ..device.session import download


class ReadWorker(QObject):
    progress = Signal(str)
    finished = Signal(object)  # DownloadResult
    failed = Signal(str)

    def __init__(self, transport: str, known: dict[str, set[str]], set_clock: bool = False, usb_wait_s: float = 300):
        super().__init__()
        self.transport = transport
        self.known = known
        self.set_clock = set_clock
        self.usb_wait_s = usb_wait_s
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    @Slot()
    def run(self) -> None:
        try:
            result = asyncio.run(self._run())
        except InterruptedError:
            self.failed.emit("cancelled")
        except Exception as e:  # noqa: BLE001 – Fehler an die Oberfläche melden
            self.failed.emit(f"{type(e).__name__}: {e}")
        else:
            self.finished.emit(result)

    async def _run(self):
        emit = self.progress.emit
        if self.transport == "usb":
            link = UsbLink.open_when_ready(wait_s=self.usb_wait_s, progress=emit, cancelled=self._cancel.is_set)
        else:
            link = await BleLink.connect(progress=emit)
        try:
            if self.set_clock and self.transport == "ble":
                await link.set_time()
                emit("ble: clock set")
            return await download(link, lambda sn, name: name in self.known.get(sn, set()), progress=emit)
        finally:
            await link.close()


class AnalysisWorker(QObject):
    """Rechnet Analysen im Hintergrund. Bekommt fertige Eingaben (gelesen im GUI-Thread), liefert Ergebnisse zurück;
    gespeichert wird im GUI-Thread."""

    progress = Signal(int, int)  # erledigt, gesamt
    result = Signal(str, object)  # record_uuid, AnalysisResult
    failed = Signal(str, str, str)  # record_uuid, Engine, Fehlertext
    finished = Signal()

    def __init__(self, jobs: list, engine_keys: list[str]):
        super().__init__()
        self.jobs = jobs  # [(record_uuid, AnalysisInput)]
        self.engine_keys = engine_keys
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    @Slot()
    def run(self) -> None:
        from ..analysis import registry

        engines = [registry.engine(k) for k in self.engine_keys]
        total = len(self.jobs) * len(engines)
        done = 0
        for uuid, inp in self.jobs:
            for eng in engines:
                if self._cancel.is_set():
                    self.finished.emit()
                    return
                try:
                    self.result.emit(uuid, eng.analyze(inp))
                except Exception as e:  # noqa: BLE001 – Fehler einer Engine stoppt die anderen nicht
                    self.failed.emit(uuid, eng.key, f"{type(e).__name__}: {e}")
                done += 1
                self.progress.emit(done, total)
        self.finished.emit()
