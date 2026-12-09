"""Verbindungen zum Gerät: USB-HID und Bluetooth LE.

Beide bieten dieselbe asynchrone Schnittstelle (``device_info``, ``read_file``, ``keepalive``, ``close``).
Die USB-Verbindung arbeitet intern blockierend; das ist für Kommandozeile und Worker-Threads in Ordnung.

USB-Regel (analyse-ekg docs/05 §12): Der Nutzer aktiviert den USB-Modus am Gerät. Erst ein beantworteter Ping
zeigt Bereitschaft. Genau EIN Ping pro Sitzung, danach Dateien am Stück, in Pausen Heartbeat 0x06 (≤ 1 s),
am Ende 0x04. Ein zweiter Ping beendet die Sitzung.
"""

from __future__ import annotations

import asyncio
import datetime as _dt
import time
from dataclasses import dataclass, field
from typing import Callable, Protocol

from ..protocol import DeviceFileNotFound, ProtocolError
from ..protocol import ble as bleproto
from ..protocol import usb as usbproto

VID, PID = 0xC25A, 0x330E

Progress = Callable[[str], None]


def _noop(_: str) -> None:
    pass


@dataclass
class DeviceInfo:
    transport: str  # "usb" | "ble"
    serial: str
    firmware: str | None = None
    model: str | None = None
    device_type: int | None = None
    raw: dict = field(default_factory=dict)


class DeviceLink(Protocol):
    transport: str

    async def device_info(self) -> DeviceInfo: ...
    async def read_file(self, name: str) -> bytes: ...
    async def keepalive(self) -> None: ...
    async def close(self) -> None: ...


# =========================================================================== USB


class UsbLink:
    """USB-HID-Sitzung. Erzeugen mit :meth:`open_when_ready`."""

    transport = "usb"

    def __init__(self, dev, ping: usbproto.PingInfo, read_timeout_s: float = 3.0):
        self._dev = dev
        self._ping = ping
        self._timeout = read_timeout_s
        self._closed = False

    # --- Aufbau ----------------------------------------------------------------

    @staticmethod
    def is_enumerated() -> bool:
        import hid

        return any(d["vendor_id"] == VID and d["product_id"] == PID for d in hid.enumerate())

    @classmethod
    def open_when_ready(
        cls,
        wait_s: float = 120.0,
        poll_s: float = 1.5,
        progress: Progress = _noop,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> "UsbLink":
        """Wartet, bis das Gerät im USB-Modus auf den Ping antwortet (genau ein erfolgreicher Ping)."""
        import hid

        deadline = time.monotonic() + wait_s
        progress("usb: warte auf Gerät im USB-Modus …")
        while time.monotonic() < deadline:
            if cancelled():
                raise InterruptedError("USB: abgebrochen")
            dev = None
            try:
                dev = hid.device()
                dev.open(VID, PID)
                raw = cls._raw_xfer(dev, usbproto.PING_FRAME, timeout_s=2.0)
                if raw is not None and len(raw) == usbproto.RESPONSE_LEN:
                    resp = usbproto.parse_response(raw)
                    ping = usbproto.parse_ping(resp)
                    progress(f"usb: Gerät bereit (Typ {ping.device_type}, SN {ping.serial})")
                    return cls(dev, ping)
            except (OSError, ProtocolError):
                pass
            if dev is not None:
                try:
                    dev.close()
                except Exception:
                    pass
            time.sleep(poll_s)
        raise TimeoutError("USB: Gerät hat nicht geantwortet. USB-Modus am Gerät eingeschaltet?")

    # --- Transfer ----------------------------------------------------------------

    @staticmethod
    def _raw_xfer(dev, frame: bytes, timeout_s: float) -> bytes | None:
        for report in usbproto.split_reports(frame):
            if dev.write(report) < 0:
                return None
        buf = bytearray()
        deadline = time.monotonic() + timeout_s
        while len(buf) < usbproto.RESPONSE_LEN and time.monotonic() < deadline:
            chunk = dev.read(usbproto.REPORT_LEN, 500)
            if chunk:
                buf += bytes(chunk)
        return bytes(buf)

    def _xfer(self, frame: bytes) -> usbproto.UsbResponse:
        if self._closed:
            raise ProtocolError("USB-Sitzung ist geschlossen")
        raw = self._raw_xfer(self._dev, frame, self._timeout)
        if raw is None:
            raise ProtocolError("USB: Senden fehlgeschlagen (Gerät hat den USB-Modus verlassen?)")
        return usbproto.parse_response(raw)

    def read_file_sync(self, name: str) -> bytes:
        resp = self._xfer(usbproto.build_request(usbproto.CMD_FILE_SIZE, name))
        try:
            if resp.status != 0:
                raise DeviceFileNotFound(name)
            size = resp.dword()
            data = bytearray()
            while len(data) < size:
                r = self._xfer(usbproto.build_request(usbproto.CMD_FILE_DATA, name))
                data += r.raw[4 : 4 + min(usbproto.CHUNK_LEN, size - len(data))]
            return bytes(data)
        finally:
            # wie die Hersteller-App: 0x0D nach jedem Dateiablauf, auch nach Fehlern
            try:
                self._xfer(usbproto.build_request(usbproto.CMD_FILE_CLOSE))
            except ProtocolError:
                pass

    def close_sync(self) -> None:
        if self._closed:
            return
        try:
            self._xfer(usbproto.build_request(usbproto.CMD_DISCONNECT))
        except ProtocolError:
            pass
        finally:
            self._closed = True
            try:
                self._dev.close()
            except Exception:
                pass

    # --- gemeinsame Schnittstelle --------------------------------------------------------

    async def device_info(self) -> DeviceInfo:
        p = self._ping
        return DeviceInfo(
            transport="usb",
            serial=p.serial,
            firmware=p.version,
            device_type=p.device_type,
            raw={"ping_struct": p.raw_struct.hex()},
        )

    async def read_file(self, name: str) -> bytes:
        return self.read_file_sync(name)

    async def keepalive(self) -> None:
        self._xfer(usbproto.build_request(usbproto.CMD_HEARTBEAT))

    async def close(self) -> None:
        self.close_sync()


# =========================================================================== BLE


def _ble_version(v) -> str | None:
    """BLE meldet "020200", USB 2.2 → einheitlich "2.2" (Original bleibt in ``raw``)."""
    s = str(v or "")
    if len(s) == 6 and s.isdigit():
        return f"{int(s[0:2])}.{int(s[2:4])}"
    return s or None


class BleLink:
    """BLE-Sitzung. Erzeugen mit :meth:`connect`."""

    transport = "ble"

    def __init__(self, client, name: str, timeout_s: float = 5.0):
        self._client = client
        self.name = name
        self._timeout = timeout_s
        self._queue: asyncio.Queue[bleproto.BleResponse] = asyncio.Queue()
        self._asm = bleproto.FrameAssembler()
        self._error: Exception | None = None

    @staticmethod
    async def discover(timeout_s: float = 10.0) -> list[tuple[str, str, int | None]]:
        """Liste (Name, Adresse, RSSI) aller Geräte mit Namen „Pulsebit …“."""
        from bleak import BleakScanner

        found = await BleakScanner.discover(timeout=timeout_s, return_adv=True)
        out = []
        for dev, adv in found.values():
            name = adv.local_name or dev.name
            if bleproto.is_device_name(name):
                out.append((name, dev.address, adv.rssi))
        return sorted(out, key=lambda t: -(t[2] or -999))

    @classmethod
    async def connect(cls, address: str | None = None, timeout_s: float = 15.0, progress: Progress = _noop) -> "BleLink":
        from bleak import BleakClient, BleakScanner

        progress("ble: suche Gerät …")
        if address:
            dev = await BleakScanner.find_device_by_address(address, timeout=timeout_s)
        else:
            dev = await BleakScanner.find_device_by_filter(
                lambda d, a: bleproto.is_device_name(a.local_name or d.name), timeout=timeout_s
            )
        if dev is None:
            raise TimeoutError("BLE: kein Gerät „Pulsebit …“ gefunden. Bluetooth am Gerät eingeschaltet?")
        client = BleakClient(dev, timeout=timeout_s)
        await client.connect()
        link = cls(client, dev.name or "")
        await client.start_notify(bleproto.NOTIFY_UUID, link._on_notify)
        progress(f"ble: verbunden mit {link.name}")
        return link

    def _on_notify(self, _sender, data: bytearray) -> None:
        try:
            for frame in self._asm.feed(bytes(data)):
                self._queue.put_nowait(frame)
        except ProtocolError as e:
            self._error = e

    async def _xfer(self, frame: bytes) -> bleproto.BleResponse:
        await self._client.write_gatt_char(bleproto.WRITE_UUID, frame, response=False)
        try:
            resp = await asyncio.wait_for(self._queue.get(), self._timeout)
        except asyncio.TimeoutError:
            if self._error:
                raise self._error
            raise ProtocolError("BLE: keine Antwort vom Gerät")
        return resp

    async def device_info(self) -> DeviceInfo:
        resp = await self._xfer(bleproto.info())
        if resp.status != bleproto.STATUS_OK:
            raise ProtocolError(f"BLE INFO: Status {resp.status}")
        info = bleproto.parse_info(resp)
        return DeviceInfo(
            transport="ble",
            serial=str(info.get("SN", "")),
            firmware=_ble_version(info.get("SoftwareVer")),
            model=info.get("Model"),
            device_type=None,
            raw=info,
        )

    async def read_file(self, name: str) -> bytes:
        resp = await self._xfer(bleproto.read_start(name))
        if resp.status != bleproto.STATUS_OK:
            raise DeviceFileNotFound(name)
        size = int.from_bytes(resp.payload[:4], "little")
        data = bytearray()
        seq = 0
        try:
            while len(data) < size:
                r = await self._xfer(bleproto.read_content(seq))
                if r.status != bleproto.STATUS_OK:
                    raise ProtocolError(f"BLE READ_CONTENT: Status {r.status}")
                data += r.payload
                seq += 1
        finally:
            await self._xfer(bleproto.read_end())
        return bytes(data[:size])

    async def set_time(self, now: _dt.datetime | None = None) -> None:
        """SCHREIBEND: Geräteuhr auf lokale Zeit stellen (nur nach Bestätigung durch den Nutzer)."""
        now = now or _dt.datetime.now()
        resp = await self._xfer(bleproto.set_time(now))
        if resp.status != bleproto.STATUS_OK:
            raise ProtocolError(f"BLE SetTIME: Status {resp.status}")

    async def keepalive(self) -> None:
        return None

    async def close(self) -> None:
        try:
            await self._client.stop_notify(bleproto.NOTIFY_UUID)
        except Exception:
            pass
        await self._client.disconnect()
