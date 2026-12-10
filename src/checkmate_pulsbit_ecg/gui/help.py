"""Hilfe im Programm: zeigt die Anleitung (docs/GUIDE.md bzw. docs/ANLEITUNG.md) als Markdown mit Bildern."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QLocale, QUrl
from PySide6.QtGui import QDesktopServices, QTextCursor, QTextDocument, QTextImageFormat
from PySide6.QtWidgets import QDialog, QHBoxLayout, QMessageBox, QPushButton, QTextBrowser, QVBoxLayout

from .. import PROJECT_URL

GUIDES = {"de": "ANLEITUNG.md"}  # Sprache -> Datei; sonst GUIDE.md (englisch)


def help_dir() -> Path | None:
    """docs/ im gebauten Programm (neben den Programmdateien) bzw. im Repository."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[3]))
    d = (base / "docs").resolve()
    return d if (d / "GUIDE.md").exists() else None


def guide_path(language: str | None = None) -> Path | None:
    d = help_dir()
    if d is None:
        return None
    lang = language or QLocale().name().split("_")[0]
    for name in (GUIDES.get(lang, ""), f"GUIDE.{lang}.md", "GUIDE.md"):
        if name and (d / name).exists():
            return d / name
    return None


def heading_slug(text: str) -> str:
    """Anker wie bei GitHub: klein, Satzzeichen weg, Leerzeichen -> Bindestrich (Umlaute bleiben)."""
    return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")


class HelpBrowser(QTextBrowser):
    """Markdown-Dateien im Fenster öffnen, alles andere (Web, Quellcode) im Standardprogramm.

    Qt legt für Markdown-Überschriften keine Anker an und zeigt Bilder in Originalgröße; beides wird nach dem Laden
    ergänzt: Anker wie bei GitHub (damit das Inhaltsverzeichnis springt), Bilder auf Fensterbreite verkleinert.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._loaded = QUrl()

    def _prepare(self) -> None:
        doc = self.document()
        block = doc.begin()
        while block.isValid():
            if block.blockFormat().headingLevel() > 0 and block.text().strip():
                cur = QTextCursor(block)
                cur.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
                fmt = cur.charFormat()
                fmt.setAnchor(True)
                fmt.setAnchorNames([heading_slug(block.text())])
                cur.mergeCharFormat(fmt)
            block = block.next()
        self._fit_images()

    def _fit_images(self) -> None:
        doc = self.document()
        avail = max(200, self.viewport().width() - 2 * int(doc.documentMargin()) - 8)
        block = doc.begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                frag = it.fragment()
                fmt = frag.charFormat()
                if fmt.isImageFormat():
                    img_fmt = fmt.toImageFormat()
                    img = doc.resource(QTextDocument.ImageResource, QUrl(img_fmt.name()))
                    natural = img.width() / max(1.0, img.devicePixelRatio()) if img is not None else 0
                    if natural:
                        width = min(natural, avail)
                        if abs(img_fmt.width() - width) > 0.5:
                            new = QTextImageFormat(img_fmt)
                            new.setWidth(width)
                            new.setHeight(img.height() * width / img.width())
                            cur = QTextCursor(doc)
                            cur.setPosition(frag.position())
                            cur.setPosition(frag.position() + frag.length(), QTextCursor.KeepAnchor)
                            cur.setCharFormat(new)
                it += 1
            block = block.next()

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self._fit_images()

    def doSetSource(self, url: QUrl, type_=QTextDocument.UnknownResource):  # noqa: N802
        if url.isLocalFile() and url.toLocalFile().endswith(".md") and Path(url.toLocalFile()).exists():
            page = QUrl(url)
            page.setFragment(None)
            if page != self._loaded:  # andere Datei: laden und Anker/Bilder ergänzen
                super().doSetSource(page, QTextDocument.MarkdownResource)
                self._loaded = page
                self._prepare()
            if url.fragment():
                self.scrollToAnchor(url.fragment())
            else:
                self.verticalScrollBar().setValue(0)
            return None
        if url.isRelative() and url.hasFragment() and not url.path():  # Sprung innerhalb der Seite
            return super().doSetSource(url, type_)
        QDesktopServices.openUrl(url)


class HelpDialog(QDialog):
    def __init__(self, parent=None, language: str | None = None):
        super().__init__(parent)
        self.setWindowTitle(self.tr("Help"))
        self.resize(900, 760)
        self.home = guide_path(language)
        self.browser = HelpBrowser()
        self.browser.setOpenLinks(True)
        self.browser.setOpenExternalLinks(False)
        back, forward, home = (QPushButton(self.tr("Back")), QPushButton(self.tr("Forward")),
                               QPushButton(self.tr("Contents")))
        back.clicked.connect(self.browser.backward)
        forward.clicked.connect(self.browser.forward)
        home.clicked.connect(self.go_home)
        self.browser.backwardAvailable.connect(back.setEnabled)
        self.browser.forwardAvailable.connect(forward.setEnabled)
        back.setEnabled(False)
        forward.setEnabled(False)
        bar = QHBoxLayout()
        for b in (back, forward, home):
            bar.addWidget(b)
        bar.addStretch(1)
        lay = QVBoxLayout(self)
        lay.addLayout(bar)
        lay.addWidget(self.browser)
        self.go_home()

    def go_home(self) -> None:
        if self.home:
            self.browser.setSource(QUrl.fromLocalFile(str(self.home)), QTextDocument.MarkdownResource)


def show_help(parent) -> HelpDialog | None:
    """Hilfe-Fenster (nicht modal, eines je Hauptfenster) zeigen; ohne Hilfedateien Hinweis auf die Website."""
    if guide_path() is None:
        QMessageBox.information(parent, QCoreApplication.translate("HelpDialog", "Help"),
                                QCoreApplication.translate(
                                    "HelpDialog", "The user guide was not found. It is available online: %1")
                                .replace("%1", f"<a href='{PROJECT_URL}'>{PROJECT_URL}</a>"))
        return None
    dlg = getattr(parent, "_help_dialog", None)
    if dlg is None:
        dlg = HelpDialog(parent)
        parent._help_dialog = dlg
    dlg.show()
    dlg.raise_()
    dlg.activateWindow()
    return dlg
