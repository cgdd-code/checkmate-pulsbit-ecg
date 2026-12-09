import pytest

from checkmate_pulsbit_ecg.protocol import ProtocolError
from checkmate_pulsbit_ecg.protocol import ble, usb
from checkmate_pulsbit_ecg.protocol.crc8 import crc8


def test_crc8_check_value():
    assert crc8(b"123456789") == 0xF4


def test_usb_request_layout():
    f = usb.build_request(usb.CMD_FILE_SIZE, "1dlc.dat")
    assert len(f) == 1152 and f[0] == 0xAC and f[1] == 0x0B
    assert f[0x0F:0x17] == b"1dlc.dat" and f[0x17] == 0
    assert f[0x47F] == crc8(f[:0x47F])
    reports = usb.split_reports(f)
    assert len(reports) == 18 and all(len(r) == 65 and r[0] == 0 for r in reports)


def _usb_response(payload: bytes, status: int = 0) -> bytes:
    r = bytearray(640)
    r[0], r[1] = 0xCA, status
    r[4 : 4 + len(payload)] = payload
    r[0x27F] = crc8(r[:0x27F])
    return bytes(r)


def test_usb_ping_parse():
    # Aufbau wie die echte Ping-Antwort des Zielgeräts (Typ 53, Version 2.2); SN ist ausgedacht.
    s = bytearray(30)
    s[0] = 53
    s[5:15] = b"1234567890"
    s[0x15], s[0x16] = 2, 2
    p = usb.parse_ping(usb.parse_response(_usb_response(bytes(s))))
    assert (p.device_type, p.serial, p.version) == (53, "1234567890", "2.2")


def test_usb_response_crc_error():
    r = bytearray(_usb_response(b"\x01\x02"))
    r[10] ^= 0xFF
    with pytest.raises(ProtocolError):
        usb.parse_response(bytes(r))


def _ble_response(payload: bytes, seq: int = 0, status: int = 0) -> bytes:
    f = bytearray([0x55, status, (~status) & 0xFF, seq & 0xFF, seq >> 8, len(payload) & 0xFF, len(payload) >> 8])
    f += payload
    f.append(crc8(f))
    return bytes(f)


def test_ble_request():
    f = ble.read_start("1dlc.dat")
    assert f[:3] == bytes([0xAA, 3, 0xFC]) and f[5:7] == b"\x09\x00" and f[7:16] == b"1dlc.dat\x00"
    assert f[-1] == crc8(f[:-1])


def test_ble_assembler_fragments_and_rt_frames():
    a = ble.FrameAssembler()
    resp1 = _ble_response(b"\x10\x00\x00\x00")
    resp2 = _ble_response(bytes(range(200)), seq=1)
    rt = bytes([0xA5, 0x5A, 6, 1, 2, 3])
    stream = b"\x00\x13" + resp1 + rt + resp2
    out = []
    for i in range(0, len(stream), 20):  # Notifications in 20-B-Stücken
        out += a.feed(stream[i : i + 20])
    assert [r.payload for r in out] == [b"\x10\x00\x00\x00", bytes(range(200))]
    assert out[1].seq == 1


def test_ble_set_time_payload():
    import datetime as dt

    f = ble.set_time(dt.datetime(2026, 12, 9, 16, 3, 5))
    assert f[1] == 22 and b'{"SetTIME":"2026-12-09,16:03:05"}' in f


def test_ble_name_filter():
    assert ble.is_device_name("Pulsebit 1234")
    assert not ble.is_device_name("PulsebitX") and not ble.is_device_name(None)
