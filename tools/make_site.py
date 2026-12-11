"""Erzeugt die Projektseite (GitHub Pages) aus site/index.template.html.

Aufruf:  python tools/make_site.py [--out _site] [--check]

- Schreibt _site/index.html (Englisch) und _site/de/index.html (Deutsch); Sprachpaare in der Vorlage stehen als
  <t-en>…</t-en><t-de>…</t-de>.
- Kopiert Screenshots (docs/images/{en,de}), Gerätezeichnung und Icon; schreibt sitemap.xml, robots.txt, .nojekyll.
- Download-Links: direkte Dateien des letzten Releases (GitHub-API, Token aus GITHUB_TOKEN falls gesetzt);
  ohne Netz bzw. ohne passende Dateien Rückfall auf …/releases/latest.
Nur Standardbibliothek, damit der Pages-Workflow nichts installieren muss.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import sys
import tomllib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "cgdd-code/checkmate-pulsbit-ecg"
REPO_URL = f"https://github.com/{REPO}"
SITE_URL = "https://cgdd-code.github.io/checkmate-pulsbit-ecg/"
LANGS = ("en", "de")

# FAQ: (Frage, Antwort) je Sprache; Antworten dürfen einfaches HTML enthalten.
FAQ = {
    "en": [
        ("Is this a medical device?",
         "No. It is experimental software and makes no diagnosis. Device findings and analysis results are hints only. "
         "If you have symptoms, see a doctor."),
        ("Which devices are supported?",
         "Only the <strong>Checkme Plus</strong> (USB device type 53, Bluetooth name “Pulsebit NNNN”, tested with "
         "firmware V2.2). Other Checkme or Pulsebit models use different formats and are not supported."),
        ("Does it need the internet or an account?",
         "No. Reading, viewing, analysis, reports and exports all work offline. There is no account, no cloud and no "
         "telemetry."),
        ("Where are my data stored?",
         "In a local archive folder: on macOS <code>~/Library/Application Support/checkmate-pulsbit-ecg</code>, on "
         "Windows <code>%LOCALAPPDATA%\\checkmate-pulsbit-ecg</code>. It holds the database, the unchanged original "
         "files and automatic backups. Copy this folder for your own backup."),
        ("Can it delete or change anything on my device?",
         "No. The program only uses read commands. The single exception is setting the device clock, which happens "
         "only after you confirm it."),
        ("Do I have to pair the device over Bluetooth?",
         "No. The Checkme Plus connects without pairing on macOS and Windows. Close the vendor app on your phone so "
         "it does not hold the connection."),
        ("Does it run on Linux or on Intel Macs?",
         "There are ready-made builds for Windows (x64) and macOS on Apple Silicon. On Linux and Intel Macs you can "
         "run it from the source code (see the user guide), or build the macOS app yourself."),
        ("Which export formats are available?",
         "Original device files, CSV, JSON, EDF+ and WFDB (PhysioNet), plus PDF reports in A4 landscape at true "
         "scale."),
        ("Why are there two analysis engines?",
         "Checkmate Basic is the program’s own, simple and fully documented engine; NeuroKit2 is an established "
         "open-source toolbox that additionally measures intervals such as QRS and QTc. Seeing two independent "
         "opinions makes it easier to judge a hint – but both remain hints."),
    ],
    "de": [
        ("Ist das ein Medizinprodukt?",
         "Nein. Es ist experimentelle Software und stellt keine Diagnose. Gerätebefunde und Analyseergebnisse sind "
         "nur Hinweise. Bei Beschwerden geh zur Ärztin oder zum Arzt."),
        ("Welche Geräte werden unterstützt?",
         "Nur das <strong>Checkme Plus</strong> (USB-Gerätetyp 53, Bluetooth-Name „Pulsebit NNNN“, getestet mit "
         "Firmware V2.2). Andere Checkme- oder Pulsebit-Modelle nutzen andere Formate und werden nicht unterstützt."),
        ("Braucht das Programm Internet oder ein Konto?",
         "Nein. Auslesen, Ansehen, Analyse, Berichte und Exporte funktionieren offline. Es gibt kein Konto, keine "
         "Cloud und keine Telemetrie."),
        ("Wo liegen meine Daten?",
         "In einem lokalen Archivordner: unter macOS <code>~/Library/Application Support/checkmate-pulsbit-ecg</code>, "
         "unter Windows <code>%LOCALAPPDATA%\\checkmate-pulsbit-ecg</code>. Darin liegen die Datenbank, die "
         "unveränderten Originaldateien und automatische Sicherungen. Für eine eigene Sicherung diesen Ordner kopieren."),
        ("Kann das Programm etwas auf meinem Gerät löschen oder ändern?",
         "Nein. Es nutzt nur Lesebefehle. Einzige Ausnahme ist das Stellen der Geräteuhr, und das nur nach deiner "
         "Bestätigung."),
        ("Muss ich das Gerät per Bluetooth koppeln?",
         "Nein. Das Checkme Plus verbindet sich unter macOS und Windows ohne Kopplung. Die Hersteller-App auf dem "
         "Handy schließen, damit sie die Verbindung nicht belegt."),
        ("Läuft es unter Linux oder auf Intel-Macs?",
         "Fertige Programme gibt es für Windows (x64) und macOS mit Apple Silicon. Unter Linux und auf Intel-Macs "
         "läuft es aus dem Quellcode (siehe Anleitung), oder du baust die macOS-App selbst."),
        ("Welche Exportformate gibt es?",
         "Original-Gerätedateien, CSV, JSON, EDF+ und WFDB (PhysioNet), dazu PDF-Berichte im A4-Querformat in "
         "Originalgröße."),
        ("Warum gibt es zwei Analyse-Engines?",
         "Checkmate Basic ist die eigene, einfache und vollständig dokumentierte Engine; NeuroKit2 ist eine bewährte "
         "Open-Source-Bibliothek, die zusätzlich Intervalle wie QRS und QTc misst. Zwei unabhängige Meinungen machen "
         "es leichter, einen Hinweis einzuordnen – Hinweise bleiben es trotzdem."),
    ],
}


def project_version() -> str:
    with open(ROOT / "pyproject.toml", "rb") as f:
        return tomllib.load(f)["project"]["version"]


def latest_release() -> tuple[str | None, dict[str, str]]:
    """(Version, {"win": url, "mac": url}) des letzten Releases; leer bei Fehlern."""
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "make_site"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.load(r)
    except Exception as e:  # noqa: BLE001 – Seite soll auch offline entstehen
        print(f"Hinweis: letztes Release nicht abrufbar ({e}); Links auf /releases/latest", file=sys.stderr)
        return None, {}
    links = {}
    for a in data.get("assets", []):
        name, url = a["name"], a["browser_download_url"]
        if name.endswith("-windows-x64.zip"):
            links["win"] = url
        elif name.endswith("-macos-arm64.dmg"):
            links["mac"] = url
    return data.get("tag_name", "").lstrip("v") or None, links


def faq_html(lang: str) -> str:
    out = []
    for q, a in FAQ[lang]:
        out.append(f"      <details><summary>{html.escape(q)}</summary><p>{a}</p></details>")
    return "\n".join(out)


def faq_jsonld(lang: str) -> str:
    data = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "inLanguage": lang,
        "mainEntity": [
            {"@type": "Question", "name": q,
             "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", a)}}
            for q, a in FAQ[lang]
        ],
    }
    # "</" im Skriptblock vermeiden
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def render(template: str, lang: str, values: dict[str, str]) -> str:
    other = "de" if lang == "en" else "en"
    text = re.sub(rf"<t-{other}>.*?</t-{other}>", "", template, flags=re.S)
    text = re.sub(rf"</?t-{lang}>", "", text)
    # Kommentar der Vorlage entfernen
    text = re.sub(r"<!--\s*Vorlage der Projektseite.*?-->\n", "", text, flags=re.S)
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], text)


def check(out: Path) -> list[str]:
    problems = []
    for page in (out / "index.html", out / "de" / "index.html"):
        text = page.read_text(encoding="utf-8")
        if re.search(r"</?t-(en|de)>|\{\{\w+\}\}", text):
            problems.append(f"{page}: Reste von Sprachmarken oder Platzhaltern")
        for ref in re.findall(r'(?:src|href)="([^"#:]+)"', text):
            target = (page.parent / ref).resolve()
            if ref.endswith("/") or ref == ".":
                target = target / "index.html"
            if not target.exists():
                problems.append(f"{page}: fehlt {ref}")
        if text.count("<h1") != 1:
            problems.append(f"{page}: nicht genau eine h1")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="_site")
    ap.add_argument("--check", action="store_true", help="Bilder, Links und Platzhalter prüfen")
    args = ap.parse_args()
    out = (ROOT / args.out).resolve()
    if out.exists():
        shutil.rmtree(out)
    (out / "de").mkdir(parents=True)

    for lang in LANGS:
        shutil.copytree(ROOT / "docs" / "images" / lang, out / "images" / lang)
    shutil.copy(ROOT / "docs" / "images" / "device.png", out / "device.png")
    shutil.copy(ROOT / "src" / "checkmate_pulsbit_ecg" / "gui" / "icon.png", out / "icon.png")

    rel_version, links = latest_release()
    version = rel_version or project_version()
    latest = f"{REPO_URL}/releases/latest"
    blob, tree = f"{REPO_URL}/blob/main", f"{REPO_URL}/tree/main"
    template = (ROOT / "site" / "index.template.html").read_text(encoding="utf-8")
    url = {"en": SITE_URL, "de": SITE_URL + "de/"}

    for lang in LANGS:
        root = "" if lang == "en" else "../"
        values = {
            "lang": lang,
            "root": root,
            "self": "./",
            "img": f"{root}images/{lang}",
            "site": SITE_URL,
            "canonical": url[lang],
            "url_en": url["en"],
            "url_de": url["de"],
            "version": version,
            "dl_win": links.get("win", latest),
            "dl_mac": links.get("mac", latest),
            "releases": latest,
            "releases_all": f"{REPO_URL}/releases",
            "repo": REPO_URL,
            "blob": blob,
            "tree": tree,
            "guide": f"{blob}/docs/{'GUIDE' if lang == 'en' else 'ANLEITUNG'}.md",
            "protocol": f"{blob}/protocol/README{'' if lang == 'en' else '.de'}.md",
            "faq_html": faq_html(lang),
            "faq_jsonld": faq_jsonld(lang),
        }
        page = out / ("index.html" if lang == "en" else "de/index.html")
        page.write_text(render(template, lang, values), encoding="utf-8")

    # og:image zeigt auf die absolute URL; relative Bildpfade in der Seite sind für den Check gedacht
    (out / ".nojekyll").write_text("")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}sitemap.xml\n")
    alts = "".join(f'\n    <xhtml:link rel="alternate" hreflang="{l}" href="{url[l]}"/>' for l in LANGS)
    entries = "".join(f"\n  <url>\n    <loc>{url[l]}</loc>{alts}\n  </url>" for l in LANGS)
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">'
        f"{entries}\n</urlset>\n")

    print(f"Seite erzeugt: {out} (Version {version}, Downloads: {', '.join(sorted(links)) or 'Releases-Seite'})")
    if args.check:
        problems = check(out)
        for p in problems:
            print("FEHLER:", p, file=sys.stderr)
        if problems:
            return 1
        print("Prüfung ok.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
