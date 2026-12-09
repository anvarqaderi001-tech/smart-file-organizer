"""Main window and application start-up."""
from __future__ import annotations

import sys

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtWidgets import QApplication
from qfluentwidgets import (FluentIcon as FIF, FluentWindow, NavigationItemPosition, SplashScreen, Theme,
                            isDarkTheme, qconfig, setFontFamilies, setTheme, setThemeColor)

from app import i18n
from app.config import APP_TITLE_EN, APP_TITLE_FA, APP_TITLE_KU, Settings, assets_dir, font_path
from app.core.db import Database
from app.i18n import t
from app.ui.assistant import AssistantPage
from app.ui.pages import CategoriesPage, HistoryPage, HomePage, SearchPage, SettingsPage

ACCENT_LIGHT, ACCENT_DARK = "#0d9488", "#14b8a6"   # teal; the lighter one reads better on a dark window
TITLES = {"fa": APP_TITLE_FA, "ckb": APP_TITLE_KU}
THEMES = {"auto": Theme.AUTO, "light": Theme.LIGHT, "dark": Theme.DARK}


class MainWindow(FluentWindow):
    def __init__(self, db: Database, settings: Settings):
        super().__init__()
        self.db, self.s = db, settings
        self.setWindowTitle(TITLES.get(i18n.language(), APP_TITLE_EN))
        icon = assets_dir() / "icon.png"
        if icon.is_file():
            self.setWindowIcon(QIcon(str(icon)))
        self.resize(1360, 860)
        self.setMinimumSize(1080, 680)

        self.splash = SplashScreen(self.windowIcon(), self)
        self.splash.setIconSize(QSize(96, 96))
        self.show()

        self.assistant = AssistantPage(db, settings, self)
        self.home = HomePage(db, settings, self)
        self.search = SearchPage(db, self)
        self.categories = CategoriesPage(db, self)
        self.history = HistoryPage(db, self)
        self.settings_page = SettingsPage(db, settings, self)

        self.addSubInterface(self.assistant, FIF.ROBOT, t("nav.assistant"))
        self.addSubInterface(self.home, FIF.HOME, t("nav.home"))
        self.addSubInterface(self.search, FIF.SEARCH, t("nav.search"))
        self.addSubInterface(self.categories, FIF.TAG, t("nav.categories"))
        self.addSubInterface(self.history, FIF.HISTORY, t("nav.history"))
        self.addSubInterface(self.settings_page, FIF.SETTING, t("nav.settings"), NavigationItemPosition.BOTTOM)
        self.navigationInterface.setExpandWidth(220)
        self.navigationInterface.setReturnButtonVisible(False)

        # keep views in sync
        self.home.indexChanged.connect(self._index_changed)
        self.assistant.indexChanged.connect(self._index_changed)
        self.assistant.results.changed.connect(self._files_changed)
        self.search.categoriesChanged.connect(self.categories.reload)
        self.search.results.changed.connect(self._files_changed)
        self.categories.results.changed.connect(self._files_changed)
        self.history.filesChanged.connect(self._files_changed)
        self.settings_page.themeChanged.connect(lambda k: setTheme(THEMES.get(k, Theme.AUTO)))
        self.settings_page.indexCleared.connect(self._index_changed)
        self.stackedWidget.currentChanged.connect(self._page_changed)

        self.search.run_search()
        self.switchTo(self.assistant)
        self.splash.finish()

    def _index_changed(self):
        self.home.refresh_stats()
        self.search.results.refresh()
        self.categories.reload()

    def _files_changed(self):
        self.history.reload()
        self._index_changed()

    def _page_changed(self, _i):
        w = self.stackedWidget.currentWidget()
        if w is self.history:
            self.history.reload()
        elif w is self.categories:
            self.categories.reload()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if i18n.is_rtl():  # navigation sits on the right: keep the title bar clear of it
            self.titleBar.move(0, 0)
            self.titleBar.resize(self.width() - 48, self.titleBar.height())

    def closeEvent(self, e):
        for w in (self.home.worker, self.assistant.worker):
            if w and w.isRunning():
                w.scanner.cancel()
                w.wait(5000)
        super().closeEvent(e)


def apply_accent(*_):
    setThemeColor(ACCENT_DARK if isDarkTheme() else ACCENT_LIGHT)


def apply_language(app: QApplication, settings: Settings) -> None:
    i18n.set_language(settings.language)
    app.setLayoutDirection(Qt.RightToLeft if i18n.is_rtl() else Qt.LeftToRight)


def setup_app(settings: Settings) -> QApplication:
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("SmartFileOrganizer")
    families = []
    for w in ("Regular", "Bold"):
        fid = QFontDatabase.addApplicationFont(str(font_path(w)))
        if fid >= 0:
            families += QFontDatabase.applicationFontFamilies(fid)
    family = families[0] if families else "Segoe UI"
    setFontFamilies([family, "Segoe UI", "Tahoma"])
    app.setFont(QFont(family, 10))
    apply_language(app, settings)
    setTheme(THEMES.get(settings.theme, Theme.AUTO))
    apply_accent()
    qconfig.themeChanged.connect(apply_accent)
    return app


def run() -> int:
    settings = Settings.load()
    app = setup_app(settings)
    if not settings.welcome_done:           # first start only: choose the language
        from app.ui.welcome import WelcomeDialog
        dlg = WelcomeDialog()
        if not dlg.exec() or dlg.choice is None:
            return 0
        settings.language, settings.welcome_done = dlg.choice, True
        settings.save()
        apply_language(app, settings)
    db = Database()
    win = MainWindow(db, settings)
    win.show()
    code = app.exec()
    db.close()
    return code
