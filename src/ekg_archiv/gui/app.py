"""Start der Oberfläche: Sprache laden, Hinweis bestätigen lassen, Archiv öffnen (mit Backup), Hauptfenster."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, QSettings, QTranslator
from PySide6.QtWidgets import QApplication, QMessageBox

from .. import APP_ID, APP_NAME, __version__
from ..archive import Archive
from ..config import default_data_dir

I18N_DIR = Path(__file__).resolve().parent.parent / "i18n"


def install_translators(app: QApplication, language: str) -> list[QTranslator]:
    """Lädt ekg_archiv_<lang>.qm und die Qt-Standardtexte. Neue Sprache = neue .ts/.qm-Datei, kein Code."""
    locale = QLocale(language) if language else QLocale.system()
    QLocale.setDefault(locale)
    out = []
    own = QTranslator(app)
    if own.load(locale, "ekg_archiv", "_", str(I18N_DIR)):
        app.installTranslator(own)
        out.append(own)
    qt = QTranslator(app)
    if qt.load(locale, "qtbase", "_", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(qt)
        out.append(qt)
    return out


def main(argv: list[str] | None = None) -> int:
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName(APP_ID)
    settings = QSettings(APP_ID, APP_ID)
    install_translators(app, settings.value("language", "") or "")

    from .dialogs import ensure_disclaimer_accepted
    from .main_window import MainWindow

    if not ensure_disclaimer_accepted(None, settings):
        return 0
    data_dir = Path(settings.value("data_dir", "") or default_data_dir())
    try:
        archive = Archive(data_dir)
    except Exception as e:  # noqa: BLE001
        QMessageBox.critical(None, APP_NAME, f"{data_dir}\n\n{e}")
        return 1
    win = MainWindow(archive, settings)
    win.show()
    code = app.exec()
    archive.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
