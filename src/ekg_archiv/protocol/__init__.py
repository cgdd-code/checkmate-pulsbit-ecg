"""Draht-Protokolle: USB-HID (AC-Frames) und BLE (AA/55-Frames), gemeinsame CRC-8."""


class ProtocolError(Exception):
    """Ungültiger oder unerwarteter Frame vom Gerät."""


class DeviceFileNotFound(Exception):
    """Das Gerät meldet: Datei nicht vorhanden."""
