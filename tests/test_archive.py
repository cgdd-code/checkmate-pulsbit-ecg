import asyncio
import datetime as dt

import pytest

from checkmate_pulsbit_ecg.archive import Archive
from checkmate_pulsbit_ecg.device import formats
from checkmate_pulsbit_ecg.device.link import DeviceInfo
from checkmate_pulsbit_ecg.device.session import download
from checkmate_pulsbit_ecg.protocol import DeviceFileNotFound

from .synth import dlc_record, ecg_file, users_file

NAMES = ["20261201080000", "20261202080000", "20261203080000", "20261203200000"]
SLOTS = [0, 0, 2, 1]


class FakeLink:
    """Gerät im Speicher – ersetzt USB/BLE in Tests."""

    transport = "fake"

    def __init__(self, files: dict[str, bytes]):
        self.files = files
        self.reads: list[str] = []

    async def device_info(self):
        return DeviceInfo(transport="fake", serial="SN-TEST", firmware="2.2")

    async def read_file(self, name):
        self.reads.append(name)
        if name not in self.files:
            raise DeviceFileNotFound(name)
        return self.files[name]

    async def keepalive(self):
        pass

    async def close(self):
        pass


def _device(names=NAMES, slots=SLOTS):
    files = {n: ecg_file(seed=i) for i, n in enumerate(names)}
    files[formats.LIST_FILE] = b"".join(dlc_record(n, user=s) for n, s in zip(names, slots))
    files[formats.USERS_FILE] = users_file()
    return FakeLink(files)


@pytest.fixture
def archive(tmp_path):
    a = Archive(tmp_path / "data")
    yield a
    a.close()


def test_download_and_import(archive):
    link = _device()
    res = asyncio.run(download(link, archive.known_record_names("SN-TEST")))
    rep = archive.import_download(res)
    assert len(rep.added) == 4 and not rep.conflicts
    rows = archive.recordings()
    assert [r["device_user_slot"] for r in rows] == SLOTS
    assert rows[0]["person_id"] is None  # Einzelbetrieb: zunächst ohne Person
    persons = {p.default_label: p for p in archive.persons()}
    assert set(persons) == {"A", "B"} and persons["A"].label() == "Benutzer A"
    assert archive.ecg(rows[2]["record_uuid"]).hr == 70

    # zweiter Durchlauf lädt nur Liste + Benutzer, keine bekannten Aufnahmen
    link2 = _device()
    res2 = asyncio.run(download(link2, archive.known_record_names("SN-TEST")))
    assert set(link2.reads) == {formats.LIST_FILE, formats.USERS_FILE} and len(res2.skipped) == 4


def test_missing_file_on_device(archive):
    link = _device()
    del link.files[NAMES[1]]
    res = asyncio.run(download(link))
    assert res.missing == [NAMES[1]]
    assert len(archive.import_download(res).added) == 3


def test_conflict_is_not_overwritten(archive):
    archive.import_download(asyncio.run(download(_device())))
    link = _device()
    link.files[NAMES[0]] = ecg_file(seed=99)
    rep = archive.import_download(asyncio.run(download(link)))
    assert rep.conflicts == [NAMES[0]] and rep.duplicates == NAMES[1:]


def test_assign_rename_history(archive):
    archive.import_download(asyncio.run(download(_device())))
    pa = next(p for p in archive.persons() if p.default_label == "A")
    pb = next(p for p in archive.persons() if p.default_label == "B")
    archive.rename_person(pa.person_id, "Erika")
    assert next(p for p in archive.persons() if p.person_id == pa.person_id).label() == "Erika"

    # alle aus dem Einzelbetrieb gesammelt A zuordnen
    single = [r["record_uuid"] for r in archive.recordings(unassigned=True)]
    assert archive.assign(single, pa.person_id, note="Einzelbetrieb war A") == 2
    # eine am Gerät falsch zugeordnete Aufnahme (B) umhängen
    wrong = archive.recordings(person_id=pb.person_id)[0]["record_uuid"]
    archive.assign([wrong], pa.person_id)
    h = archive.history(wrong)
    assert [(x["source"], x["old_person_id"], x["new_person_id"]) for x in h] == [
        ("device", None, pb.person_id),
        ("manual", pb.person_id, pa.person_id),
    ]
    assert archive.recordings()[2]["device_user_slot"] == 2  # Gerätezuordnung bleibt erhalten
    assert len(archive.recordings(person_id=pa.person_id)) == 4


def test_selection_and_calendar(archive):
    archive.import_download(asyncio.run(download(_device())))
    assert archive.recording_days()[dt.date(2026, 12, 3)] == 2
    assert len(archive.recordings(date_from=dt.date(2026, 12, 2), date_to=dt.date(2026, 12, 2))) == 1
    assert len(archive.recordings(days=[dt.date(2026, 12, 1), dt.date(2026, 12, 3)])) == 3


def test_backup_rotation(tmp_path):
    Archive(tmp_path / "d", backup_keep=3).close()
    for _ in range(5):
        Archive(tmp_path / "d").close()
    assert len(list((tmp_path / "d" / "backups").glob("*.sqlite"))) == 3


def test_legacy_data_migration(tmp_path):
    from checkmate_pulsbit_ecg.config import migrate_legacy_data

    old, new = tmp_path / "ekg-archiv", tmp_path / "checkmate-pulsbit-ecg"
    a = Archive(old)
    a.import_download(asyncio.run(download(_device())))
    a.close()
    assert migrate_legacy_data(new, old) == old
    assert len(Archive(new).recordings()) == 4 and (old / "archiv.sqlite").exists()
    assert migrate_legacy_data(new, old) is None  # nur einmal, nichts überschreiben
