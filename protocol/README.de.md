# Checkme Plus – Gerät, Protokoll und Dateiformate

[English](README.md)

Dieser Ordner sammelt alles, was wir über das Einkanal-EKG-Gerät **Checkme Plus** herausgefunden haben. Er richtet sich an
alle, die **eigene Software** für dieses Gerät schreiben möchten, und ist eigenständig nutzbar: Das Programm in diesem
Repository wird dafür nicht gebraucht.

> **Unabhängiges Projekt.** „Checkme“, „Pulsebit“ und „ViHealth“ sind Marken ihrer jeweiligen Inhaber. Dieses Projekt
> steht in keinerlei Verbindung zu den Markeninhabern oder Herstellern und wird von ihnen weder unterstützt noch geprüft.
> Die Angaben stammen aus der Analyse der öffentlich erhältlichen Hersteller-Apps und aus Beobachtungen am eigenen Gerät.
> Sie können unvollständig oder falsch sein. **Nichts hier ist ein medizinischer Rat; die Software ist kein Medizinprodukt.**

## Welches Gerät?

| Merkmal | Wert |
|---|---|
| Handelsname / Aufkleber | **Checkme Plus** (z. B. bei Amazon als ASIN B0BBRGNNLH) |
| USB-Kennung | HID, VID `0xC25A`, PID `0x330E`, Produktname „Checkme Lite“ |
| Gerätetyp (USB-Ping) | **53** – in der Windows-App des Herstellers „Pulsebit EX“ |
| Bluetooth-LE-Name | **`Pulsebit NNNN`** (letzte vier Ziffern der Seriennummer); keine Service-UUID in der Werbung, kein Pairing |
| Getestete Firmware | V2.2 (`SoftwareVer` `020200`), Hardware `CC`, Region CE |
| Benutzer | Ein-Benutzer-Betrieb oder zwei Benutzer „A“ und „B“ |
| Aufnahmedauer | 30 s, 60 s oder 5 min (am Gerät einstellbar; 5 min nur mit Kabel-Elektroden) |
| Speicher | 100 Aufnahmen (laut Anleitung) |

Andere Checkme-/Pulsebit-Modelle (z. B. Checkme Pro, Typ 0/19) nutzen verwandte, aber **andere** Formate. Sie wurden nur
statisch untersucht und gehören nicht zum Umfang.

## Kurzreferenz

**Prüfsumme (USB und BLE):** CRC-8, Polynom `0x07`, Init `0x00`, ohne Reflexion, ohne XOR-out (CRC-8/SMBUS);
`crc8("123456789") = 0xF4`.

### USB (HID)

- Keine Report-ID. Schreiben: 65 Byte (`0x00` + 64), Lesen: 64 Byte.
- **Ping/Erkennung:** 640 × `0x43`, ohne CRC. Die Antwort enthält ab Offset 4 ein 30-Byte-Struct: Gerätetyp,
  Seriennummer (ASCII, Offset 5), Version (Offset 0x16 = Major, 0x15 = Minor).
- **Anfrage** 1152 Byte: `[0]=0xAC`, `[1]=Befehl`, `[0x0F…]` = Dateiname (ASCII, NUL-terminiert),
  `[0x47F]` = CRC-8 über Byte 0…0x47E.
- **Antwort** 640 Byte: `[0]=0xCA`, `[1]=Status` (0 = OK), `[2…3]=0`, Nutzlast ab 4, `[0x27F]` = CRC-8 über 0…0x27E.

| Befehl | Bedeutung |
|---|---|
| `0x0B` | Datei öffnen → u32-Größe ab Offset 4 (Status ≠ 0: Datei fehlt) |
| `0x0C` | nächster Block, bis 635 Byte ab Offset 4 |
| `0x0D` | Datei schließen (nach jeder Datei, auch nach Fehlern) |
| `0x06` | Heartbeat |
| `0x04` | Sitzung beenden |

**Sitzungsregel (am Gerät getestet):** Der Nutzer schaltet am Gerät den USB-Modus ein. Pro Aktivierung **genau ein Ping**,
dann alle Dateien am Stück, in Pausen etwa jede Sekunde ein Heartbeat `0x06`, am Ende `0x04`. Ein zweiter Ping beendet
die Sitzung; danach bleibt das Gerät angemeldet, nimmt aber keine Befehle mehr an, bis der USB-Modus erneut eingeschaltet wird.

### Bluetooth LE

| | UUID |
|---|---|
| Service | `14839ac4-7d7e-415c-9a42-167340cf2339` |
| Schreiben (write without response) | `8b00ace7-eb0b-49b0-bbe9-9aee0a26e1a3` |
| Notify | `0734594a-a8e7-4b1a-a6b1-cd5243059a57` |

- Anfrage: `AA cmd ~cmd seq(u16 LE) len(u16 LE) Nutzlast crc8`
- Antwort: `55 status ~status seq len Nutzlast crc8` (Notifications kommen fragmentiert; nach Länge zusammensetzen).
  Echtzeit-Frames `A5 5A len …` können dazwischen liegen und werden übersprungen.

| Cmd | Name | Nutzlast → Antwort |
|---|---|---|
| 20 | INFO | – → 256 Byte JSON, mit NUL aufgefüllt (`SN`, `Model`, `SoftwareVer`, `HardwareVer`, `BranchCode`, …) |
| 3 | READ_START | Dateiname + NUL → u32-Größe (Status 1, Nutzlast `09 00 00 00` = Datei fehlt) |
| 4 | READ_CONTENT | – (seq = 0, 1, 2, …) → bis 512 Byte |
| 5 | READ_END | – |
| 22 | PARA_SYNC | `{"SetTIME":"yyyy-MM-dd,HH:mm:ss"}` (Ortszeit) – **schreibt aufs Gerät** (stellt die Uhr) |

Die Geräteuhr lässt sich nicht auslesen. Aufnahmenamen sind Geräte-Ortszeit ohne Zeitzone.

### Dateien (über USB und BLE byte-identisch)

| Datei | Inhalt |
|---|---|
| `usr.dat` | 4 Benutzerplätze × 27 Byte (Namen „A“–„D“) |
| `1dlc.dat` | Liste **aller** Aufnahmen, je 17 Byte, ohne Dateikopf |
| `yyyyMMddHHmmss` | eine Wellenformdatei pro Aufnahme (Name aus dem Listeneintrag) |

**Listeneintrag (17 Byte):** Jahr u16 LE, Monat, Tag, Stunde, Minute, Sekunde, Herzfrequenz u16 LE, Byte 9 (1 bei
„Poor Signal“, sonst 0), Bytes 10–14 nicht entschlüsselt (Byte 14 = `0xFF`), **Byte 15 = Benutzer** (0 Ein-Benutzer-Betrieb,
1 = A, 2 = B), Byte 16 = 0.

**Wellenformdatei:** 44-Byte-Kopf, dann Herzfrequenz-Serie (u16 pro Sekunde), dann int16-LE-Samples mit **250 Hz**,
`mV = Rohwert × 4033 / 3145632`.

| Offset | Typ | Feld |
|---|---|---|
| 0 | u16 | `hrsDataSize` (Bytes der HR-Serie; Nenndauer = `hrsDataSize / 2` s) |
| 2 | u32 | `waveDataSize` (Bytes der Samples) |
| 6 | u16 | Herzfrequenz |
| 8 | i16 | ST × 100 (mV) |
| 10 | u16 | QRS (ms) |
| 12 | u16 | PVCs |
| 14 | u16 | QTc (ms) |
| 16 | u32 | result (siehe unten) |
| 20 | u8 | measureMode (Ableitung) |
| 21 | u8 | filterMode |
| 22 | u16 | QT (ms) |
| 24–43 | – | null |

Samplezahl = Nenndauer × 250 **+ 1** (30 s → 7501 Samples).

| measureMode | Elektroden | Position | Ableitung |
|---|---|---|---|
| 1 | Gehäuse | linke Handfläche – rechter Daumen | Lead I |
| 2 | Gehäuse | linkes Knie – rechter Daumen | Lead II |
| 5 | Gehäuse | Bauch – rechter Daumen | Lead II |
| 6 | Gehäuse | unter der linken Brust – rechter Daumen | Chest Lead |
| 3 | Kabel | beide Handgelenke | Lead I |
| 4 | Kabel | Brustkorb | Lead II |

**result:** `0` = regelmäßiger Rhythmus, `0xFFFFFFFF` = keine Auswertung (Poor Signal; HF/QRS/QT/QTc/ST sind 0). Sonst eine
Bitmaske: Bit 0 hohe HF, 1 niedrige HF, 2 unregelmäßig, 3 PVCs, 4 Pause, 5 Vorhofflimmern, 6 breiter QRS, 7 QTc lang,
8 QTc kurz, 9 ST-Hebung, 10 ST-Senkung (Einzelbits nur statisch belegt).

## Ausführliche Dokumente

| Datei | Inhalt |
|---|---|
| [`00_architecture_overview.md`](00_architecture_overview.md) | Überblick, Zielgerät, Aufbau der Hersteller-Apps |
| [`01_transport_bluetooth.md`](01_transport_bluetooth.md) | BLE: GATT, Framing, Befehle, Timing, macOS-Hinweise |
| [`02_transport_usb.md`](02_transport_usb.md) | USB-HID: Deskriptor, Reports, Sitzungsverhalten |
| [`03_protocol_specification.md`](03_protocol_specification.md) | USB-AC-Protokoll, Ping-Struct, Download-Ablauf, Vergleich USB/BLE |
| [`04_ecg_data_model.md`](04_ecg_data_model.md) | Dateiformate, Kopffelder, measureMode, result-Bits |
| [`05_audit_and_verification.md`](05_audit_and_verification.md) | Prüfliste, Hypothesenregister (offen: H11, H22–H26), Protokolle der Hardware-Tests |
| [`06_implementierung_und_luecken.md`](06_implementierung_und_luecken.md) | Wissensstand und verbleibende Lücken für ein Ausleseprogramm |
| [`schemas/ecg_recording.schema.json`](schemas/ecg_recording.schema.json) | sprachneutrales Datenmodell |
| [`hwtest/`](hwtest/) | kleine, nur lesende Testskripte (Python, hidapi/bleak) der Hardware-Tests |

Verweise wie „`07` R-…“ in diesen Dokumenten beziehen sich auf die Anforderungen an das Programm: `docs/requirements.de.md`.

**Belege.** Jede Angabe trägt eine Quelle: `[SRC-AND: Datei:Zeile]` (dekompilierte Android-App ViHealth 2.75.71,
SDK `com.lepu.blepro`), `[SRC-WIN: exe | 0xVA]` (Windows-App „Checkme Browser Pro“ 2.5.0, Disassembly),
`[HW-USB: Datum]` / `[HW-BLE: Datum]` (am echten Gerät beobachtet). Unbestätigtes ist mit `[HYPOTHESE]` markiert und in
`05` §2 gelistet. Die Hersteller-Binaries sind **nicht** enthalten; wer ein Zitat nachprüfen will, besorgt sie selbst
(siehe `AGENTS.md` im Repository-Wurzelverzeichnis).

## Regeln, an die wir uns gehalten haben

- Nur **lesende** Befehle, mit einer Ausnahme: einmal die Uhr stellen (`PARA_SYNC`/`SetTIME`) mit Zustimmung des Besitzers.
  Keine Lösch-, Firmware- oder Konfigurationsbefehle.
- Kein Schutz- oder Verschlüsselungsmechanismus wurde umgangen (das Gerät nutzt nach unserem Wissen keinen).
- Kein Code und keine Binaries der Hersteller werden weitergegeben.
- Echte Aufnahmen sind Gesundheitsdaten und werden nie eingecheckt. Seriennummern und Messwerte in den Protokollen sind anonymisiert.
