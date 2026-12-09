# Checkme Plus – device, protocol and file formats

[Deutsch](README.de.md)

This folder collects everything we found out about the **Checkme Plus** single-lead ECG device. It is meant for people
who want to write **their own software** for this device. It is self-contained: you do not need the application
in this repository to use it.

> **Independent project.** “Checkme”, “Pulsebit” and “ViHealth” are trademarks of their respective owners. This
> project has no affiliation whatsoever with the trademark owners or manufacturers and is not endorsed or reviewed by
> them. The information was obtained by analysing the publicly available vendor applications and by observing our own
> device. It may be incomplete or wrong. **Nothing here is medical advice; the software is not a medical device.**

## Which device?

| Property | Value |
|---|---|
| Trade name / label | **Checkme Plus** (sold e.g. as Amazon ASIN B0BBRGNNLH) |
| USB identity | HID, VID `0xC25A`, PID `0x330E`, product string “Checkme Lite” |
| Device type (USB ping) | **53** – the vendor’s Windows app calls it “Pulsebit EX” |
| Bluetooth LE name | **`Pulsebit NNNN`** (last four digits of the serial number); no service UUID in the advertisement, no pairing |
| Firmware tested | V2.2 (`SoftwareVer` `020200`), hardware `CC`, region CE |
| Users | single-user mode, or two users “A” and “B” |
| Recording length | 30 s, 60 s or 5 min (set on the device; 5 min only with cable electrodes) |
| Memory | 100 recordings (manual) |

Other Checkme/Pulsebit models (e.g. Checkme Pro, type 0/19) use related but **different** formats. They were only
analysed statically and are out of scope.

## Quick reference

**Checksum (USB and BLE):** CRC-8, polynomial `0x07`, init `0x00`, no reflection, no XOR-out (CRC-8/SMBUS);
`crc8("123456789") = 0xF4`.

### USB (HID)

- No report ID. Write 65 bytes (`0x00` + 64), read 64 bytes.
- **Ping / detection:** 640 × `0x43`, no CRC. The response carries a 30-byte struct at offset 4: device type, serial
  number (ASCII, offset 5), version (offset 0x16 = major, 0x15 = minor).
- **Request** 1152 bytes: `[0]=0xAC`, `[1]=command`, `[0x0F…]` = file name (ASCII, NUL-terminated),
  `[0x47F]` = CRC-8 over bytes 0…0x47E.
- **Response** 640 bytes: `[0]=0xCA`, `[1]=status` (0 = OK), `[2…3]=0`, payload from 4, `[0x27F]` = CRC-8 over 0…0x27E.

| Command | Meaning |
|---|---|
| `0x0B` | open file → u32 size at offset 4 (status ≠ 0: file missing) |
| `0x0C` | next chunk, up to 635 bytes at offset 4 |
| `0x0D` | close file (after every file, also after errors) |
| `0x06` | heartbeat |
| `0x04` | end session |

**Session rule (tested):** the user switches on USB mode on the device. Send **exactly one ping** per activation,
read all files back to back, send a heartbeat `0x06` about every second during pauses, end with `0x04`.
A second ping ends the session; afterwards the device stays enumerated but rejects writes until USB mode is switched
on again.

### Bluetooth LE

| | UUID |
|---|---|
| Service | `14839ac4-7d7e-415c-9a42-167340cf2339` |
| Write (write without response) | `8b00ace7-eb0b-49b0-bbe9-9aee0a26e1a3` |
| Notify | `0734594a-a8e7-4b1a-a6b1-cd5243059a57` |

- Request: `AA cmd ~cmd seq(u16 LE) len(u16 LE) payload crc8`
- Response: `55 status ~status seq len payload crc8` (notifications are fragmented; reassemble by length).
  Real-time frames `A5 5A len …` may be interleaved and can be skipped.

| Cmd | Name | Payload → response |
|---|---|---|
| 20 | INFO | – → 256 bytes NUL-padded JSON (`SN`, `Model`, `SoftwareVer`, `HardwareVer`, `BranchCode`, …) |
| 3 | READ_START | file name + NUL → u32 size (status 1, payload `09 00 00 00` = file missing) |
| 4 | READ_CONTENT | – (seq = 0, 1, 2, …) → up to 512 bytes |
| 5 | READ_END | – |
| 22 | PARA_SYNC | `{"SetTIME":"yyyy-MM-dd,HH:mm:ss"}` (local time) – **writes to the device** (sets the clock) |

The device clock cannot be read. Recording names are device local time without a time zone.

### Files (identical over USB and BLE)

| File | Content |
|---|---|
| `usr.dat` | 4 user slots × 27 bytes (names “A”–“D”) |
| `1dlc.dat` | list of **all** recordings, 17 bytes each, no file header |
| `yyyyMMddHHmmss` | one waveform file per recording (name from the list entry) |

**List entry (17 bytes):** year u16 LE, month, day, hour, minute, second, heart rate u16 LE, byte 9 (1 on “poor
signal”, otherwise 0), bytes 10–14 not decoded (byte 14 = `0xFF`), **byte 15 = user** (0 single-user mode, 1 = A,
2 = B), byte 16 = 0.

**Waveform file:** 44-byte header, then heart-rate series (u16 per second), then int16 LE samples at **250 Hz**,
`mV = raw × 4033 / 3145632`.

| Offset | Type | Field |
|---|---|---|
| 0 | u16 | `hrsDataSize` (bytes of the HR series; nominal duration = `hrsDataSize / 2` s) |
| 2 | u32 | `waveDataSize` (bytes of samples) |
| 6 | u16 | heart rate |
| 8 | i16 | ST × 100 (mV) |
| 10 | u16 | QRS (ms) |
| 12 | u16 | PVCs |
| 14 | u16 | QTc (ms) |
| 16 | u32 | result (see below) |
| 20 | u8 | measureMode (lead) |
| 21 | u8 | filterMode |
| 22 | u16 | QT (ms) |
| 24–43 | – | zero |

Sample count = nominal duration × 250 **+ 1** (30 s → 7501 samples).

| measureMode | Electrodes | Placement | Lead |
|---|---|---|---|
| 1 | built-in | left palm – right thumb | Lead I |
| 2 | built-in | left knee – right thumb | Lead II |
| 5 | built-in | abdomen – right thumb | Lead II |
| 6 | built-in | below left chest – right thumb | Chest lead |
| 3 | cable | both wrists | Lead I |
| 4 | cable | chest | Lead II |

**result:** `0` = regular rhythm, `0xFFFFFFFF` = unable to analyse (poor signal; HR/QRS/QT/QTc/ST are 0). Otherwise a
bit mask: bit 0 fast HR, 1 slow HR, 2 irregular, 3 PVCs, 4 pause, 5 atrial fibrillation, 6 wide QRS, 7 long QTc,
8 short QTc, 9 ST elevation, 10 ST depression (single bits only verified statically).

## Detailed documents (German)

| File | Content |
|---|---|
| [`00_architecture_overview.md`](00_architecture_overview.md) | overview, target device, how the vendor apps are built |
| [`01_transport_bluetooth.md`](01_transport_bluetooth.md) | BLE: GATT, framing, commands, timing, macOS notes |
| [`02_transport_usb.md`](02_transport_usb.md) | USB HID: descriptor, reports, session behaviour |
| [`03_protocol_specification.md`](03_protocol_specification.md) | USB AC protocol, ping struct, download flow, USB/BLE comparison |
| [`04_ecg_data_model.md`](04_ecg_data_model.md) | file formats, header fields, measureMode, result bits |
| [`05_audit_and_verification.md`](05_audit_and_verification.md) | audit checklist, hypothesis register (open: H11, H22–H26), hardware test logs |
| [`06_implementierung_und_luecken.md`](06_implementierung_und_luecken.md) | consolidated knowledge and remaining gaps for a reader app |
| [`schemas/ecg_recording.schema.json`](schemas/ecg_recording.schema.json) | language-neutral data model |
| [`hwtest/`](hwtest/) | small read-only test scripts (Python, hidapi/bleak) used for the hardware tests |

**Citations.** Every fact carries a source tag: `[SRC-AND: file:line]` (decompiled Android app ViHealth 2.75.71,
SDK `com.lepu.blepro`), `[SRC-WIN: exe | 0xVA]` (Windows app “Checkme Browser Pro” 2.5.0, disassembly),
`[HW-USB: date]` / `[HW-BLE: date]` (observed on a real device). Unverified points are tagged `[HYPOTHESE]` and listed
in `05` §2. The vendor binaries are **not** included; obtain them yourself if you want to re-check a citation
(see `AGENTS.md` in the repository root).

## Rules we followed

- Only **read** commands were sent, except setting the clock (`PARA_SYNC`/`SetTIME`) once, with the owner’s consent.
  No delete, firmware or configuration commands.
- No encryption or protection mechanism was bypassed (none is used by this device as far as we know).
- No vendor code or binaries are redistributed.
- Real recordings are health data and are never committed. Serial numbers and measured values in the logs are
  anonymised.
