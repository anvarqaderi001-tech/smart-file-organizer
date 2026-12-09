"""Shared UI helpers: buttons, background workers, notifications."""
from __future__ import annotations

import subprocess
import sys
import traceback
from dataclasses import asdict
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QWidget
from qfluentwidgets import (BodyLabel, InfoBar, InfoBarPosition, MessageBox, PrimaryPushButton, PushButton,
                            RadioButton, TransparentPushButton)

from app.core.scanner import Scanner
from app.i18n import t


def button(text: str, icon=None, kind: str = "normal", parent: QWidget | None = None):
    cls = {"primary": PrimaryPushButton, "flat": TransparentPushButton}.get(kind, PushButton)
    b = cls(parent)
    b.setText(text)
    if icon is not None:
        b.setIcon(icon)
    return b


class RadioRow(QWidget):
    """Radio button with its own text label (the stock one cuts off its text in right-to-left layouts).

    Put `.radio` in a QButtonGroup; isChecked / setChecked / toggled work like on a normal radio button."""
    toggled = Signal(bool)

    def __init__(self, text: str, parent: QWidget | None = None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.radio = RadioButton()
        self.label = BodyLabel(text)
        self.label.setCursor(Qt.PointingHandCursor)
        self.label.mousePressEvent = lambda _e: self.radio.isEnabled() and self.radio.click()
        row.addWidget(self.radio)
        row.addWidget(self.label)
        row.addStretch(1)
        self.radio.toggled.connect(self.toggled)

    def isChecked(self) -> bool:
        return self.radio.isChecked()

    def setChecked(self, on: bool) -> None:
        self.radio.setChecked(on)


radio = RadioRow


def notify(parent: QWidget, kind: str, title: str, content: str = "", ms: int = 3500):
    fn = {"success": InfoBar.success, "error": InfoBar.error,
          "warning": InfoBar.warning}.get(kind, InfoBar.info)
    fn(title=title, content=content, isClosable=True, duration=ms,
       position=InfoBarPosition.TOP, parent=parent.window())


def confirm(parent: QWidget, title: str, content: str) -> bool:
    box = MessageBox(title, content, parent.window())
    box.yesButton.setText(t("yes"))
    box.cancelButton.setText(t("no"))
    return bool(box.exec())


def restart_app():
    """Start a fresh copy of the program and quit this one."""
    from PySide6.QtWidgets import QApplication
    cmd = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, *sys.argv]
    subprocess.Popen(cmd)
    QApplication.quit()


def open_path(path: str):
    QDesktopServices.openUrl(QUrl.fromLocalFile(path))


def open_folder(path: str):
    """Open Explorer with the file selected (falls back to just the folder)."""
    p = Path(path)
    if sys.platform == "win32" and p.exists():
        subprocess.Popen(["explorer", "/select,", str(p)])
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(p.parent)))


class FuncWorker(QThread):
    """Run fn(*args) in the background; emits ok(result) or failed(message)."""
    ok = Signal(object)
    failed = Signal(str)
    progress = Signal(int, int)

    def __init__(self, fn, *args, with_progress: bool = False, **kwargs):
        super().__init__()
        self.fn, self.args, self.kwargs = fn, args, kwargs
        if with_progress:
            self.kwargs["on_progress"] = lambda a, b: self.progress.emit(a, b)

    def run(self):
        try:
            self.ok.emit(self.fn(*self.args, **self.kwargs))
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self.failed.emit(str(e))


class ScanWorker(QThread):
    progress = Signal(dict)
    finished_scan = Signal(dict)

    def __init__(self, db, settings, roots: list[str], force: bool = False, deep: bool = True,
                 only_kinds: list[str] | None = None):
        super().__init__()
        self.scanner = Scanner(db, settings, on_progress=lambda p: self.progress.emit(asdict(p)))
        self.roots, self.force, self.deep, self.only_kinds = roots, force, deep, only_kinds

    def run(self):
        pr = self.scanner.run(self.roots, force=self.force, deep=self.deep, only_kinds=self.only_kinds)
        self.finished_scan.emit(asdict(pr))


def keep(obj: QObject, worker: QThread):
    """Keep a reference to a running worker so it is not garbage collected."""
    lst = obj.__dict__.setdefault("_workers", [])
    lst.append(worker)
    worker.finished.connect(lambda: lst.remove(worker) if worker in lst else None)
    worker.start()
    return worker

