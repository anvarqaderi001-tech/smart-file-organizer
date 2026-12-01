"""Shared UI helpers: buttons, background workers, notifications."""
from __future__ import annotations

import subprocess
import sys
import traceback
from dataclasses import asdict
from pathlib import Path

from PySide6.QtCore import QObject, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QWidget
from qfluentwidgets import (InfoBar, InfoBarPosition, MessageBox, PrimaryPushButton, PushButton,
                            TransparentPushButton)

from app.core.scanner import Scanner
from app.i18n import t


def button(text: str, icon=None, kind: str = "normal", parent: QWidget | None = None):
    cls = {"primary": PrimaryPushButton, "flat": TransparentPushButton}.get(kind, PushButton)
    b = cls(parent)
    b.setText(text)
    if icon is not None:
        b.setIcon(icon)
    return b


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

    def __init__(self, db, settings, roots: list[str], force: bool = False):
        super().__init__()
        self.scanner = Scanner(db, settings, on_progress=lambda p: self.progress.emit(asdict(p)))
        self.roots, self.force = roots, force

    def run(self):
        pr = self.scanner.run(self.roots, force=self.force)
        self.finished_scan.emit(asdict(pr))


def keep(obj: QObject, worker: QThread):
    """Keep a reference to a running worker so it is not garbage collected."""
    lst = obj.__dict__.setdefault("_workers", [])
    lst.append(worker)
    worker.finished.connect(lambda: lst.remove(worker) if worker in lst else None)
    worker.start()
    return worker

