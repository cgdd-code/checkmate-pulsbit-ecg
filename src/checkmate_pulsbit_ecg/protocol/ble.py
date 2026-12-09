"""BLE-Protokoll (Lepu/Viatom „AA/55“-Frames), am Zielgerät geprüft.

GATT: Service 14839ac4-…, Write 8b00ace7-… (write-without-response), Notify 0734594a-….
Request:  [AA][cmd][~cmd][seq u16 LE][len u16 LE][payload][CRC-8 über alles davor]
Response: [55][status][~status][seq u16][len u16][payload][CRC-8]
Echtzeit-Frames [A5][5A][totalLen]… können eingestreut sein und werden verworfen.
Belege: analyse-ekg docs/01, docs/05 §7–§11.
"""

from __future__ import annotations

import datetime as _dt
import json
from dataclasses import dataclass

from . import ProtocolError
from .crc8 import crc8

SERVICE_UUID = "14839ac4-7d7e-415c-9a42-167340cf2339"
WRITE_UUID = "8b00ace7-eb0b-49b0-bbe9-9aee0a26e1a3"
NOTIFY_UUID = "0734594a-a8e7-4b1a-a6b1-cd5243059a57"
NAME_PREFIX = "Pulsebit"  # Werbename "Pulsebit ####" (letzte 4 Ziffern der SN)

CMD_READ_START = 3
CMD_READ_CONTENT = 4
CMD_READ_END = 5
CMD_INFO = 20
CMD_PARA_SYNC = 22  # schreibend (SetTIME)

STATUS_OK = 0


def build_request(cmd: int, seq: int = 0, payload: bytes = b"") -> bytes:
    f = bytearray(
        [0xAA, cmd & 0xFF, (~cmd) & 0xFF, seq & 0xFF, (seq >> 8) & 0xFF, len(payload) & 0xFF, (len(payload) >> 8) & 0xFF]
    )
    f += payload
    f.append(crc8(f))
    return bytes(f)


def read_start(filename: str) -> bytes:
    return build_request(CMD_READ_START, 0, filename.encode("ascii") + b"\x00")


def read_content(seq: int) -> bytes:
    return build_request(CMD_READ_CONTENT, seq)


def read_end() -> bytes:
    return build_request(CMD_READ_END)


def info() -> bytes:
    return build_request(CMD_INFO)


def set_time(now: _dt.datetime) -> bytes:
    """SCHREIBEND: Geräteuhr stellen. ``now`` = lokale Zeit, wie die Hersteller-App (docs/05 §11)."""
    body = json.dumps({"SetTIME": now.strftime("%Y-%m-%d,%H:%M:%S")}, separators=(",", ":")).encode("ascii")
    return build_request(CMD_PARA_SYNC, 0, body)


def is_device_name(name: str | None) -> bool:
    return bool(name) and name.split(" ", 1)[0] == NAME_PREFIX


@dataclass(frozen=True)
class BleResponse:
    raw: bytes

    @property
    def status(self) -> int:
        return self.raw[1]

    @property
    def seq(self) -> int:
        return int.from_bytes(self.raw[3:5], "little")

    @property
    def payload(self) -> bytes:
        return self.raw[7:-1]


class FrameAssembler:
    """Setzt Notifications zu vollständigen 0x55-Antworten zusammen.

    Verwirft Bytes vor einem gültigen Frame-Anfang und eingestreute Echtzeit-Frames (A5 5A len …).
    Frames mit falscher CRC lösen ProtocolError aus.
    """

    MAX_LEN = 8 + 0xFFFF

    def __init__(self) -> None:
        self._buf = bytearray()

    def feed(self, data: bytes) -> list[BleResponse]:
        self._buf += data
        out: list[BleResponse] = []
        buf = self._buf
        while buf:
            if buf[0] == 0xA5:
                if len(buf) < 3:
                    break
                if buf[1] == 0x5A:
                    total = buf[2]
                    if total < 4:
                        del buf[:1]
                        continue
                    if len(buf) < total:
                        break
                    del buf[:total]
                    continue
            if buf[0] != 0x55:
                i = _next_start(buf)
                if i < 0:
                    buf.clear()
                    break
                del buf[:i]
                continue
            if len(buf) < 7:
                break
            if buf[2] != (~buf[1]) & 0xFF:
                del buf[:1]
                continue
            n = 8 + int.from_bytes(buf[5:7], "little")
            if len(buf) < n:
                break
            frame = bytes(buf[:n])
            del buf[:n]
            if crc8(frame[:-1]) != frame[-1]:
                raise ProtocolError("BLE-Antwort: CRC-8 falsch")
            out.append(BleResponse(frame))
        return out


def _next_start(buf: bytearray) -> int:
    idx = [i for i in (buf.find(0x55, 1), buf.find(0xA5, 1)) if i >= 0]
    return min(idx) if idx else -1


def parse_info(resp: BleResponse) -> dict:
    text = resp.payload.split(b"\x00", 1)[0].decode("utf-8", "replace")
    return json.loads(text) if text else {}
