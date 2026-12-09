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
