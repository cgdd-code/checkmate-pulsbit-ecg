"""CRC-8/SMBUS (Polynom 0x07, Init 0x00, ohne Reflexion, ohne XOR-out).

Gleiche Prüfsumme für USB- und BLE-Frames (analyse-ekg docs/03 §2, docs/01 §5).
Prüfwert: crc8(b"123456789") == 0xF4.
"""


def _make_table() -> bytes:
    table = bytearray(256)
    for i in range(256):
        c = i
        for _ in range(8):
            c = ((c << 1) ^ 0x07) & 0xFF if c & 0x80 else (c << 1) & 0xFF
        table[i] = c
    return bytes(table)


_TABLE = _make_table()


def crc8(data: bytes | bytearray | memoryview) -> int:
    c = 0
    for b in data:
        c = _TABLE[c ^ b]
    return c
