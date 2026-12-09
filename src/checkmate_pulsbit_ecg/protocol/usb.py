"""USB-HID-Protokoll (AC-Frames), am Zielgerät geprüft.

Request 1152 B: [0]=0xAC, [1]=CMD, [0x0F..]=Dateiname (ASCII, NUL), [0x47F]=CRC-8 über 0..0x47E.
Response 640 B: [0]=0xCA, [1]=Status (0 = OK), [2..3]=0, [4..]=Nutzlast, [0x27F]=CRC-8 über 0..0x27E.
Ping/Erkennung: 640 × 0x43 ohne CRC; Antwort enthält ab +4 ein 30-B-Struct.
Belege: analyse-ekg docs/02, docs/03 §1/§4/§5a, docs/05 §6/§12.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import ProtocolError
from .crc8 import crc8

REQUEST_LEN = 0x480  # 1152
RESPONSE_LEN = 0x280  # 640
REPORT_LEN = 64  # HID-Report ohne Report-ID
CHUNK_LEN = 635  # Nutzdaten je 0x0C-Antwort (640 − 4 Kopf − 1 CRC)

REQUEST_MAGIC = 0xAC
RESPONSE_MAGIC = 0xCA

CMD_DISCONNECT = 0x04
CMD_HEARTBEAT = 0x06
CMD_FILE_SIZE = 0x0B
CMD_FILE_DATA = 0x0C
CMD_FILE_CLOSE = 0x0D

PING_FRAME = b"\x43" * RESPONSE_LEN

DEVICE_TYPE_PULSEBIT_EX = 53  # Zielgerät „Checkme Plus“


def build_request(cmd: int, filename: str | bytes = b"") -> bytes:
    name = filename.encode("ascii") if isinstance(filename, str) else filename
    if len(name) > 19:
        raise ValueError("Dateiname zu lang (max. 19 Zeichen)")
    f = bytearray(REQUEST_LEN)
    f[0] = REQUEST_MAGIC
    f[1] = cmd & 0xFF
    f[0x0F : 0x0F + len(name)] = name
    f[0x47F] = crc8(f[:0x47F])
    return bytes(f)


@dataclass(frozen=True)
class UsbResponse:
    raw: bytes

    @property
    def status(self) -> int:
        return self.raw[1]

    @property
    def payload(self) -> bytes:
        return self.raw[4:0x27F]

    def dword(self, offset: int = 4) -> int:
        return int.from_bytes(self.raw[offset : offset + 4], "little")


def parse_response(raw: bytes) -> UsbResponse:
    if len(raw) != RESPONSE_LEN:
        raise ProtocolError(f"USB-Antwort hat {len(raw)} statt {RESPONSE_LEN} Bytes")
    if crc8(raw[:0x27F]) != raw[0x27F]:
        raise ProtocolError("USB-Antwort: CRC-8 falsch")
    if raw[0] != RESPONSE_MAGIC:
        raise ProtocolError(f"USB-Antwort: unerwartetes Kennbyte 0x{raw[0]:02X}")
    return UsbResponse(bytes(raw))


@dataclass(frozen=True)
class PingInfo:
    device_type: int
    serial: str
    version: str  # "Major.Minor"
    raw_struct: bytes


def parse_ping(resp: UsbResponse) -> PingInfo:
    if resp.status != 0:
        raise ProtocolError(f"Ping: Status {resp.status}")
    s = resp.raw[4:34]
    serial = s[5:0x15].split(b"\x00", 1)[0].decode("ascii", "replace")
    return PingInfo(device_type=s[0], serial=serial, version=f"{s[0x16]}.{s[0x15]}", raw_struct=bytes(s))


def split_reports(frame: bytes) -> list[bytes]:
    """Frame in HID-Output-Reports zerlegen: je Report-ID 0x00 + 64 Byte."""
    return [b"\x00" + frame[i : i + REPORT_LEN] for i in range(0, len(frame), REPORT_LEN)]
