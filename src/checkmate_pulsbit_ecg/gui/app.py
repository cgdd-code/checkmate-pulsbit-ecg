"""Start der Oberfläche: Sprache laden, Hinweis bestätigen lassen, Archiv öffnen (mit Backup), Hauptfenster."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, QSettings, QTranslator
from PySide6.QtWidgets import QApplication, QMessageBox

from .. import APP_ID, APP_NAME, LEGACY_APP_ID, __version__
from ..archive import Archive
from ..config import default_data_dir, migrate_legacy_data

I18N_DIR = Path(__file__).resolve().parent.parent / "i18n"


def install_translators(app: QApplication, language: str) -> list[QTranslator]:
    """Lädt checkmate_pulsbit_ecg_<lang>.qm und die Qt-Standardtexte. Neue Sprache = neue .ts/.qm-Datei, kein Code."""
    locale = QLocale(language) if language else QLocale.system()
    QLocale.setDefault(locale)
    out = []
    own = QTranslator(app)
    if own.load(locale, "checkmate_pulsbit_ecg", "_", str(I18N_DIR)):
        app.installTranslator(own)
        out.append(own)
    qt = QTranslator(app)
    if qt.load(locale, "qtbase", "_", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(qt)
        out.append(qt)
    return out


def migrate_legacy_settings(settings: QSettings) -> None:
    """Übernimmt Einstellungen der Vorgängerversion („ekg-archiv“), wenn noch keine eigenen existieren."""
    if settings.allKeys():
        return
    old = QSettings(LEGACY_APP_ID, LEGACY_APP_ID)
    for key in old.allKeys():
        settings.setValue(key, old.value(key))


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv)
    if "--selftest" in args:
        from ..selftest import run

        i = args.index("--selftest")
        return run(args[i + 1] if i + 1 < len(args) else None)
    app = QApplication(args)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName(APP_ID)
    from PySide6.QtGui import QIcon

    app.setWindowIcon(QIcon(str(Path(__file__).with_name("icon.png"))))  # Fenster/Taskleiste (auch aus dem Quellcode)
    settings = QSettings(APP_ID, APP_ID)
    migrate_legacy_settings(settings)
    install_translators(app, settings.value("language", "") or "")

    from .dialogs import ensure_disclaimer_accepted
    from .main_window import MainWindow

    if not ensure_disclaimer_accepted(None, settings):
        return 0
    data_dir = Path(settings.value("data_dir", "") or default_data_dir())
    if not settings.value("data_dir", ""):
        migrate_legacy_data(data_dir)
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
