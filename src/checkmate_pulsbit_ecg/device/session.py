"""Auslese-Sitzung: Geräteinfo, Benutzerplätze, Aufnahmeliste und neue Wellenformdateien in EINER Verbindung."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Iterable

from ..protocol import DeviceFileNotFound
from . import formats
from .link import DeviceInfo, DeviceLink, Progress, _noop


@dataclass
class DownloadResult:
    info: DeviceInfo
    list_raw: bytes
    records: list[formats.DlcRecord]
    users_raw: bytes | None
    users: list[formats.UserSlot] | None
    files: dict[str, bytes] = field(default_factory=dict)  # record_name -> Wellenformdatei
    missing: list[str] = field(default_factory=list)  # gelistet, aber nicht abrufbar
    skipped: list[str] = field(default_factory=list)  # bereits im Archiv


async def download(
    link: DeviceLink,
    known_record_names: Iterable[str] | Callable[[str, str], bool] = (),
    progress: Progress = _noop,
) -> DownloadResult:
    """Liest alles Nötige vom Gerät. ``known_record_names`` sind Aufnahmen, die schon im Archiv liegen
    (Menge von recordNames oder Funktion ``(serial, record_name) -> bool``)."""
    info = await link.device_info()
    progress(f"Gerät: SN {info.serial}, Firmware {info.firmware}")

    try:
        users_raw = await link.read_file(formats.USERS_FILE)
        users = formats.parse_users(users_raw)
    except DeviceFileNotFound:
        users_raw, users = None, None

    list_raw = await link.read_file(formats.LIST_FILE)
    records = formats.parse_dlc_list(list_raw)
    progress(f"{len(records)} Aufnahmen auf dem Gerät")

    if callable(known_record_names):
        is_known = lambda name: known_record_names(info.serial, name)  # noqa: E731
    else:
        known = set(known_record_names)
        is_known = known.__contains__

    result = DownloadResult(info=info, list_raw=list_raw, records=records, users_raw=users_raw, users=users)
    for rec in records:
        name = rec.record_name
        if is_known(name):
            result.skipped.append(name)
            continue
        try:
            progress(f"lade {name} …")
            result.files[name] = await link.read_file(name)
        except DeviceFileNotFound:
            result.missing.append(name)
    return result
