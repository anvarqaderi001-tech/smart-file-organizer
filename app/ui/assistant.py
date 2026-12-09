"""The assistant: a step-by-step page for people who just want "find these files and copy them here".

1 Where?  -> drives / folders      2 What?  -> file types + an optional word
3 What to do?  -> show / copy / move      4 Result  -> scan, 20 per page, then Run
"""
from __future__ import annotations

import os
import re
import shutil
import string
import sys
import time
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QFileDialog, QGridLayout, QHBoxLayout, QInputDialog,
                               QListWidgetItem, QStackedWidget, QVBoxLayout, QWidget)
from qfluentwidgets import (BodyLabel, CaptionLabel, CheckBox, FluentIcon as FIF, LineEdit, ListWidget,
                            ProgressBar, SimpleCardWidget, StrongBodyLabel, SubtitleLabel,
                            TitleLabel)

from app import i18n
from app.config import Settings
from app.core import fileops
from app.core.db import Database
from app.core.search import Filter, all_ids
from app.i18n import t
from app.ui.common import FuncWorker, ScanWorker, button, confirm, keep, notify, radio
from app.ui.results_view import ResultsView

KIND_ORDER = ["word", "excel", "pdf", "image", "powerpoint", "video", "audio", "archive", "text"]
ACTIVE, IDLE = ("#0d9488", "#2dd4bf"), ("#707070", "#a0a0a0")
BAD_NAME = re.compile(r'[\\/:*?"<>|]')


def list_drives() -> list[str]:
    """Windows drive roots (C:\\, D:\\ ...); on other systems the root and the home folder."""
    if sys.platform == "win32":
        import ctypes
        mask = ctypes.windll.kernel32.GetLogicalDrives()
        return [f"{c}:\\" for i, c in enumerate(string.ascii_uppercase) if mask & (1 << i)]
    return ["/", str(Path.home())]


def _card(layout: QVBoxLayout) -> QVBoxLayout:
    c = SimpleCardWidget()
    lay = QVBoxLayout(c)
    lay.setContentsMargins(18, 14, 18, 14)
    lay.setSpacing(8)
    layout.addWidget(c)
    return lay


class AssistantPage(QWidget):
    indexChanged = Signal()

    def __init__(self, db: Database, settings: Settings, parent=None):
        super().__init__(parent)
        self.setObjectName("assistant")
        self.db, self.s = db, settings
        self.worker: ScanWorker | None = None
        self.places: list[str] = []
        self.flt = Filter()
        self.kinds_used: list[str] = []
        self.step = 0

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 20)
        root.setSpacing(12)
        root.addWidget(TitleLabel(t("as.title")))
        sub = BodyLabel(t("as.subtitle"))
        sub.setTextColor("#606060", "#b0b0b0")
        root.addWidget(sub)

        head = QHBoxLayout()
        self.heads = [BodyLabel(f"{i18n.num(i)}. {t(f'as.step{i}')}") for i in range(1, 5)]
        for h in self.heads:
            head.addWidget(h)
            head.addSpacing(18)
        head.addStretch(1)
        root.addLayout(head)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_where())
        self.stack.addWidget(self._build_what())
        self.stack.addWidget(self._build_do())
        self.stack.addWidget(self._build_result())
        root.addWidget(self.stack, 1)

        nav = QHBoxLayout()
        self.back_btn = button(t("as.back"), FIF.LEFT_ARROW if not i18n.is_rtl() else FIF.RIGHT_ARROW)
        self.next_btn = button(t("as.next"), FIF.RIGHT_ARROW if not i18n.is_rtl() else FIF.LEFT_ARROW, "primary")
        self.again_btn = button(t("as.again"), FIF.SYNC, "flat")
        nav.addWidget(self.back_btn)
        nav.addStretch(1)
        nav.addWidget(self.again_btn)
        nav.addWidget(self.next_btn)
        root.addLayout(nav)
        self.back_btn.clicked.connect(lambda: self.go(self.step - 1))
        self.next_btn.clicked.connect(self.next)
        self.again_btn.clicked.connect(lambda: self.go(0))
        self.go(0)

    # ------------------------------------------------------------ step 1: where
    def _build_where(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        hint = BodyLabel(t("as.where_hint"))
        hint.setWordWrap(True)
        lay.addWidget(hint)

        row = QHBoxLayout()
        row.setSpacing(12)
        col = _card_in(row)
        col.addWidget(StrongBodyLabel(t("as.drives")))
        self.drives = ListWidget()
        for d in list_drives():
            try:
                free = shutil.disk_usage(d).free
                label = f"{d}   ({i18n.size(free)})"
            except OSError:
                label = d
            item = QListWidgetItem(FIF.FOLDER.icon(), "\u200e" + label)
            item.setData(Qt.UserRole, d)
            self.drives.addItem(item)
        self.drives.itemDoubleClicked.connect(lambda _it: self.add_drive())
        col.addWidget(self.drives, 1)
        add_drive = button(t("as.add_drive"), FIF.ADD)
        add_drive.clicked.connect(self.add_drive)
        add_folder = button(t("home.add_folder"), FIF.FOLDER_ADD)
        add_folder.clicked.connect(self.add_folder)
        btns = QHBoxLayout()
        btns.addWidget(add_drive)
        btns.addWidget(add_folder)
        col.addLayout(btns)

        col = _card_in(row)
        col.addWidget(StrongBodyLabel(t("as.chosen")))
        self.chosen = ListWidget()
        col.addWidget(self.chosen, 1)
        rm = button(t("home.remove"), FIF.DELETE, "flat")
        rm.clicked.connect(self.remove_place)
        col.addWidget(rm)
        lay.addLayout(row, 1)
        return w

    def _add_place(self, path: str):
        path = os.path.normpath(path)
        if path and path not in self.places:
            self.places.append(path)
            self.chosen.addItem(QListWidgetItem(FIF.FOLDER.icon(), "\u200e" + path))

    def add_drive(self):
        it = self.drives.currentItem()
        if it:
            self._add_place(it.data(Qt.UserRole))

    def add_folder(self):
        d = QFileDialog.getExistingDirectory(self, t("home.add_folder"))
        if d:
            self._add_place(d)

    def remove_place(self):
        row = self.chosen.currentRow()
        if row >= 0:
            self.chosen.takeItem(row)
            del self.places[row]

    # ------------------------------------------------------------ step 2: what
    def _build_what(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        c = _card(lay)
        c.addWidget(StrongBodyLabel(t("as.what_kinds")))
        grid = QGridLayout()
        self.kind_boxes: dict[str, CheckBox] = {}
        for i, k in enumerate(["all"] + KIND_ORDER):
            cb = CheckBox(t(f"kind.{k}"))
            cb.setChecked(k == "all")
            cb.clicked.connect(lambda _=False, key=k: self._kind_clicked(key))
            self.kind_boxes[k] = cb
            grid.addWidget(cb, i // 5, i % 5)
        c.addLayout(grid)

        c = _card(lay)
        c.addWidget(StrongBodyLabel(t("as.keyword")))
        self.keyword = LineEdit()
        self.keyword.setPlaceholderText(t("as.keyword_ph"))
        self.keyword.setClearButtonEnabled(True)
        c.addWidget(self.keyword)
        c.addWidget(BodyLabel(t("as.where_search")))
        self.m_name = radio(t("as.in_name"))
        self.m_text = radio(t("as.in_text"))
        self.m_both = radio(t("as.in_both"))
        grp = QButtonGroup(self)
        row = QHBoxLayout()
        for rb in (self.m_name, self.m_text, self.m_both):
            grp.addButton(rb.radio)
            row.addWidget(rb)
        row.addStretch(1)
        self.m_both.setChecked(True)
        c.addLayout(row)
        self.deep_note = CaptionLabel(t("as.deep_note"))
        self.deep_note.setWordWrap(True)
        self.deep_note.setTextColor("#707070", "#a0a0a0")
        c.addWidget(self.deep_note)
        self.keyword.textChanged.connect(self._update_note)
        for rb in (self.m_name, self.m_text, self.m_both):
            rb.toggled.connect(self._update_note)
        self._update_note()
        lay.addStretch(1)
        return w

    def _kind_clicked(self, key: str):
        boxes = self.kind_boxes
        if key == "all":
            for k, cb in boxes.items():
                cb.setChecked(k == "all")
        else:
            boxes["all"].setChecked(False)
            if not any(boxes[k].isChecked() for k in KIND_ORDER):
                boxes["all"].setChecked(True)

    def _update_note(self):
        self.deep_note.setVisible(self.needs_text())

    def needs_text(self) -> bool:
        """Only a word searched inside the text makes the slow, text-reading scan necessary."""
        return bool(self.keyword.text().strip()) and not self.m_name.isChecked()

    def selected_kinds(self) -> list[str]:
        """[] means every kind."""
        if self.kind_boxes["all"].isChecked():
            return []
        return [k for k in KIND_ORDER if self.kind_boxes[k].isChecked()]

    # ------------------------------------------------------------ step 3: what to do
    def _build_do(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        c = _card(lay)
        c.addWidget(StrongBodyLabel(t("as.action")))
        self.a_show = radio(t("as.act_show"))
        self.a_copy = radio(t("as.act_copy"))
        self.a_move = radio(t("as.act_move"))
        grp = QButtonGroup(self)
        for rb in (self.a_show, self.a_copy, self.a_move):
            grp.addButton(rb.radio)
            c.addWidget(rb)
        self.a_show.setChecked(True)

        self.dest_card = SimpleCardWidget()
        dl = QVBoxLayout(self.dest_card)
        dl.setContentsMargins(18, 14, 18, 14)
        dl.addWidget(StrongBodyLabel(t("as.dest")))
        row = QHBoxLayout()
        self.dest = LineEdit()
        self.dest.setLayoutDirection(Qt.LeftToRight)
        self.dest.setClearButtonEnabled(True)
        browse = button(t("browse"), FIF.FOLDER)
        browse.clicked.connect(self.browse_dest)
        new = button(t("as.new_folder"), FIF.FOLDER_ADD)
        new.clicked.connect(self.new_dest)
        row.addWidget(self.dest, 1)
        row.addWidget(browse)
        row.addWidget(new)
        dl.addLayout(row)
        self.by_kind = CheckBox(t("as.by_kind"))
        dl.addWidget(self.by_kind)
        lay.addWidget(self.dest_card)
        lay.addStretch(1)
        for rb in (self.a_show, self.a_copy, self.a_move):
            rb.toggled.connect(self._update_dest)
        self._update_dest()
        return w

    def _update_dest(self):
        self.dest_card.setVisible(not self.a_show.isChecked())

    def action(self) -> str:
        return "copy" if self.a_copy.isChecked() else "move" if self.a_move.isChecked() else "show"

    def browse_dest(self):
        d = QFileDialog.getExistingDirectory(self, t("as.dest"))
        if d:
            self.dest.setText(os.path.normpath(d))

    def new_dest(self):
        parent = QFileDialog.getExistingDirectory(self, t("as.new_folder_parent"))
        if not parent:
            return
        name, ok = QInputDialog.getText(self, t("as.new_folder_name"), t("as.new_folder_name"))
        name = name.strip().strip(".")
        if not ok or not name:
            return
        if BAD_NAME.search(name):
            notify(self, "error", t("error"), name)
            return
        self.dest.setText(os.path.normpath(os.path.join(parent, name)))   # created when the files are put there

    # ------------------------------------------------------------ step 4: result
    def _build_result(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        self.prog_card = SimpleCardWidget()
        pl = QVBoxLayout(self.prog_card)
        pl.setContentsMargins(18, 14, 18, 14)
        row = QHBoxLayout()
        self.status = StrongBodyLabel(t("as.scanning"))
        self.cancel_btn = button(t("home.cancel"), FIF.CLOSE, "flat")
        self.cancel_btn.clicked.connect(self.cancel_scan)
        row.addWidget(self.status, 1)
        row.addWidget(self.cancel_btn)
        pl.addLayout(row)
        self.progress = ProgressBar()
        self.progress.setRange(0, 100)
        pl.addWidget(self.progress)
        self.current = CaptionLabel("")
        self.current.setTextColor("#707070", "#a0a0a0")
        pl.addWidget(self.current)
        lay.addWidget(self.prog_card)

        self.summary = SubtitleLabel("")
        lay.addWidget(self.summary)
        self.run_btn = button("", FIF.PLAY, "primary")
        self.run_btn.clicked.connect(self.run_action)
        self.results = ResultsView(self.db, extra_buttons=[self.run_btn])
        self.results.btn_copy.hide()      # the assistant's own "Run" does the copy / move for all results
        self.results.btn_move.hide()
        lay.addWidget(self.results, 1)
        return w

    # ------------------------------------------------------------ navigation
    def go(self, step: int):
        self.step = max(0, min(3, step))
        self.stack.setCurrentIndex(self.step)
        for i, h in enumerate(self.heads):
            h.setTextColor(*(ACTIVE if i == self.step else IDLE))
            f = h.font()
            f.setBold(i == self.step)
            h.setFont(f)
        last = self.step == 3
        self.back_btn.setVisible(self.step > 0)
        self.next_btn.setVisible(not last)
        self.again_btn.setVisible(last)
        self.next_btn.setText(t("as.start") if self.step == 2 else t("as.next"))
        self.next_btn.setIcon(FIF.PLAY if self.step == 2 else
                              (FIF.RIGHT_ARROW if not i18n.is_rtl() else FIF.LEFT_ARROW))

    def next(self):
        if self.step == 0 and not self.places:
            notify(self, "warning", t("as.need_place"))
        elif self.step == 2:
            if self.action() != "show" and not self.dest.text().strip():
                notify(self, "warning", t("as.need_dest"))
            else:
                self.start()
        else:
            self.go(self.step + 1)

    # ------------------------------------------------------------ scan
    def build_filter(self) -> Filter:
        kw = self.keyword.text().strip()
        flt = Filter(folders=list(self.places), kinds=self.selected_kinds())
        if kw:
            if self.m_name.isChecked():
                flt.filename = kw
            else:
                flt.text = kw
                flt.text_column = "body" if self.m_text.isChecked() else ""
        return flt

    def start(self):
        self.flt = self.build_filter()
        self.kinds_used = self.selected_kinds()
        self.go(3)
        self.back_btn.setEnabled(False)
        self.again_btn.setEnabled(False)
        self.prog_card.show()
        self.cancel_btn.setEnabled(True)
        self.progress.setValue(0)
        self.status.setText(t("as.scanning"))
        self.summary.setText("")
        self.results.hide()
        self.run_btn.setEnabled(False)
        self.worker = ScanWorker(self.db, self.s, list(self.places), deep=self.needs_text(),
                                 only_kinds=self.kinds_used or None)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished_scan.connect(self._on_done)
        self.worker.start()

    def cancel_scan(self):
        if self.worker:
            self.worker.scanner.cancel()
            self.cancel_btn.setEnabled(False)

    def _on_progress(self, p: dict):
        if p["phase"] == "listing":
            self.status.setText(f"{t('scan.listing')}  {i18n.num(p['found'])}")
        else:
            pct = int(100 * p["done"] / p["todo"]) if p["todo"] else 100
            self.progress.setValue(pct)
            self.status.setText(f"{t('scan.indexing')}  {i18n.num(p['done'])} / {i18n.num(p['todo'])}  "
                                f"({i18n.num(pct)}٪ · {i18n.num(int(time.time() - p['started']))}s)")
        self.current.setText(p["current"][-140:])

    def _on_done(self, p: dict):
        self.prog_card.hide()
        self.back_btn.setEnabled(True)
        self.again_btn.setEnabled(True)
        self.results.show()
        self.results.set_filter(self.flt)
        total = self.results.total
        self.summary.setText(t("as.summary", n=i18n.num(total)) if total else t("as.found_none"))
        self._update_run_button()
        if p["phase"] == "cancelled":
            notify(self, "warning", t("scan.cancelled"))
        self.indexChanged.emit()

    def _update_run_button(self):
        act = self.action()
        self.run_btn.setVisible(act != "show")
        self.run_btn.setEnabled(self.results.total > 0)
        if act != "show":
            self.run_btn.setText(t(f"as.run_{act}", n=i18n.num(self.results.total)))

    # ------------------------------------------------------------ run
    def run_action(self):
        act, dest = self.action(), self.dest.text().strip()
        ids = all_ids(self.db, self.flt)
        if act == "show" or not ids or not dest:
            return
        if not confirm(self, t(f"t.title_{act}"), t("t.confirm", n=i18n.num(len(ids)), op=t(f"t.op_{act}"),
                                                     dest=dest)):
            return
        by_kind = {k: t(f"kind.{k}") for k in KIND_ORDER + ["other"]} if self.by_kind.isChecked() else False
        self.run_btn.setEnabled(False)
        w = FuncWorker(fileops.transfer, self.db, ids, dest, act, by_kind=by_kind, with_progress=True)
        w.ok.connect(self._transfer_done)
        w.failed.connect(self._transfer_failed)
        keep(self, w)

    def _transfer_done(self, res):
        notify(self, "success" if not res.failed else "warning", t("done"),
               t("t.done", ok=i18n.num(res.ok), failed=i18n.num(len(res.failed))) + "\n" + t("t.undo_hint"), 7000)
        self.results.refresh()
        self._update_run_button()
        self.results.changed.emit()       # history and other pages reload

    def _transfer_failed(self, msg: str):
        notify(self, "error", t("error"), msg)
        self._update_run_button()


def _card_in(row: QHBoxLayout) -> QVBoxLayout:
    c = SimpleCardWidget()
    lay = QVBoxLayout(c)
    lay.setContentsMargins(18, 14, 18, 14)
    lay.setSpacing(8)
    row.addWidget(c, 1)
    return lay
