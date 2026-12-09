"""Application pages."""
from __future__ import annotations

import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QFileDialog, QGridLayout, QHBoxLayout,
                               QHeaderView, QListWidgetItem, QTableWidgetItem, QVBoxLayout, QWidget)
from qfluentwidgets import (BodyLabel, CaptionLabel, ColorPickerButton, ComboBox, FluentIcon as FIF,
                            IconWidget, LineEdit, ListWidget, MessageBoxBase, PlainTextEdit,
                            ProgressBar, SimpleCardWidget, SingleDirectionScrollArea, SpinBox,
                            StrongBodyLabel, SubtitleLabel, SwitchButton, TableWidget, TitleLabel)

from app import i18n
from app.config import APP_TITLE_EN, APP_TITLE_FA, APP_VERSION, Settings, data_dir
from app.core import fileops, ocr
from app.core.db import Database
from app.core.search import Filter, search
from app.i18n import t
from app.ui.common import ScanWorker, button, confirm, notify, restart_app
from app.ui.filter_panel import FilterPanel
from app.ui.results_view import KIND_COLORS, ResultsView


class Page(QWidget):
    """Base page: title + scrollable/non-scrollable body."""

    def __init__(self, name: str, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName(name)
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(28, 20, 28, 20)
        self.root.setSpacing(12)
        self.root.addWidget(TitleLabel(title))
        if subtitle:
            s = BodyLabel(subtitle)
            s.setWordWrap(True)
            s.setTextColor("#606060", "#b0b0b0")
            self.root.addWidget(s)


def _scroll(widget: QWidget) -> SingleDirectionScrollArea:
    area = SingleDirectionScrollArea(orient=Qt.Vertical)
    area.setWidget(widget)
    area.setWidgetResizable(True)
    area.setStyleSheet("QScrollArea{background:transparent;border:none}")
    widget.setStyleSheet("background:transparent")
    return area


# ====================================================================== home
class StatCard(SimpleCardWidget):
    def __init__(self, icon, label: str, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        iw = IconWidget(icon)
        iw.setFixedSize(32, 32)
        lay.addWidget(iw)
        col = QVBoxLayout()
        self.value = SubtitleLabel("—")
        col.addWidget(self.value)
        cap = CaptionLabel(label)
        cap.setTextColor("#707070", "#a0a0a0")
        col.addWidget(cap)
        lay.addLayout(col, 1)


class HomePage(Page):
    indexChanged = Signal()

    def __init__(self, db: Database, settings: Settings, parent=None):
        super().__init__("home", t("home.title"), t("home.subtitle"), parent)
        self.db, self.s = db, settings
        self.worker: ScanWorker | None = None

        stats = QHBoxLayout()
        self.c_files = StatCard(FIF.DOCUMENT, t("home.stats.files"))
        self.c_size = StatCard(FIF.FOLDER, t("home.stats.size"))
        self.c_err = StatCard(FIF.INFO, t("home.stats.errors"))
        for c in (self.c_files, self.c_size, self.c_err):
            stats.addWidget(c)
        self.root.addLayout(stats)

        self.kinds_card = SimpleCardWidget()
        self.kinds_lay = QHBoxLayout(self.kinds_card)
        self.kinds_lay.setContentsMargins(18, 10, 18, 10)
        self.root.addWidget(self.kinds_card)

        if not ocr.available():
            warn = CaptionLabel("⚠ " + t("home.ocr_missing"))
            warn.setTextColor("#b45309", "#fbbf24")
            self.root.addWidget(warn)

        # folders
        card = SimpleCardWidget()
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 14, 18, 14)
        head = QHBoxLayout()
        head.addWidget(StrongBodyLabel(t("home.folders")))
        head.addStretch(1)
        add = button(t("home.add_folder"), FIF.ADD)
        add.clicked.connect(self.add_folder)
        self.rm = button(t("home.remove"), FIF.DELETE, "flat")
        self.rm.clicked.connect(self.remove_folder)
        head.addWidget(self.rm)
        head.addWidget(add)
        cl.addLayout(head)
        self.folders = ListWidget()
        self.folders.setMinimumHeight(140)
        cl.addWidget(self.folders, 1)
        self.root.addWidget(card, 1)

        # scan controls
        ctl = SimpleCardWidget()
        sl = QVBoxLayout(ctl)
        sl.setContentsMargins(18, 14, 18, 14)
        row = QHBoxLayout()
        self.scan_btn = button(t("home.scan"), FIF.SYNC, "primary")
        self.full_btn = button(t("home.rescan_all"), FIF.UPDATE)
        self.pause_btn = button(t("home.pause"), FIF.PAUSE)
        self.cancel_btn = button(t("home.cancel"), FIF.CLOSE, "flat")
        for b in (self.scan_btn, self.full_btn, self.pause_btn, self.cancel_btn):
            row.addWidget(b)
        row.addStretch(1)
        sl.addLayout(row)
        self.progress = ProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        sl.addWidget(self.progress)
        self.status = BodyLabel("")
        self.status.setWordWrap(True)
        sl.addWidget(self.status)
        self.current = CaptionLabel("")
        self.current.setTextColor("#707070", "#a0a0a0")
        sl.addWidget(self.current)
        self.root.addWidget(ctl)

        self.scan_btn.clicked.connect(lambda: self.start_scan(False))
        self.full_btn.clicked.connect(lambda: self.start_scan(True))
        self.pause_btn.clicked.connect(self.toggle_pause)
        self.cancel_btn.clicked.connect(self.cancel_scan)
        self._load_folders()
        self._set_running(False)
        self.refresh_stats()

    # ---------------------------------------------- folders
    def _load_folders(self):
        self.folders.clear()
        for r in self.s.roots:
            it = QListWidgetItem(FIF.FOLDER.icon(), r)
            self.folders.addItem(it)
        if not self.s.roots:
            self.status.setText(t("home.no_folders"))

    def add_folder(self):
        d = QFileDialog.getExistingDirectory(self, t("home.add_folder"))
        if d and d not in self.s.roots:
            self.s.roots.append(d)
            self.s.save()
            self._load_folders()
            self.status.setText("")

    def remove_folder(self):
        it = self.folders.currentItem()
        if it:
            self.s.roots.remove(it.text())
            self.s.save()
            self._load_folders()

    # ---------------------------------------------- stats
    def refresh_stats(self):
        st = self.db.stats()
        self.c_files.value.setText(i18n.num(st["files"]))
        self.c_size.value.setText(i18n.size(st["bytes"]))
        self.c_err.value.setText(i18n.num(st["errors"]))
        while self.kinds_lay.count():
            w = self.kinds_lay.takeAt(0).widget()
            if w:
                w.deleteLater()
        for kind, n in sorted(st["kinds"].items(), key=lambda x: -x[1]):
            lab = BodyLabel(f"<span style='color:{KIND_COLORS.get(kind, '#777')}'>●</span> "
                            f"{t('kind.' + kind)}: <b>{i18n.num(n)}</b>")
            self.kinds_lay.addWidget(lab)
        self.kinds_lay.addStretch(1)
        self.kinds_card.setVisible(bool(st["kinds"]))

    # ---------------------------------------------- scanning
    def _set_running(self, running: bool):
        self.scan_btn.setEnabled(not running)
        self.full_btn.setEnabled(not running)
        self.pause_btn.setEnabled(running)
        self.cancel_btn.setEnabled(running)
        self.pause_btn.setText(t("home.pause"))
        self.pause_btn.setIcon(FIF.PAUSE)

    def start_scan(self, force: bool):
        if not self.s.roots:
            notify(self, "warning", t("home.no_folders"))
            return
        self.worker = ScanWorker(self.db, self.s, list(self.s.roots), force)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished_scan.connect(self._on_done)
        self._set_running(True)
        self.progress.setValue(0)
        self.worker.start()

    def toggle_pause(self):
        sc = self.worker.scanner if self.worker else None
        if not sc:
            return
        if sc.paused:
            sc.resume()
            self.pause_btn.setText(t("home.pause"))
            self.pause_btn.setIcon(FIF.PAUSE)
            self.progress.resume()
        else:
            sc.pause()
            self.pause_btn.setText(t("home.resume"))
            self.pause_btn.setIcon(FIF.PLAY)
            self.progress.pause()

    def cancel_scan(self):
        if self.worker:
            self.worker.scanner.cancel()

    def _summary(self, p: dict) -> str:
        return t("scan.summary", found=i18n.num(p["found"]), done=i18n.num(p["done"]),
                 skipped=i18n.num(p["skipped"]), errors=i18n.num(p["errors"]), removed=i18n.num(p["removed"]))

    def _on_progress(self, p: dict):
        if p["phase"] == "listing":
            self.status.setText(f"{t('scan.listing')}  {i18n.num(p['found'])}")
        else:
            pct = int(100 * p["done"] / p["todo"]) if p["todo"] else 100
            self.progress.setValue(pct)
            el = time.time() - p["started"]
            self.status.setText(f"{t('scan.indexing')}  {i18n.num(p['done'])} / {i18n.num(p['todo'])}  "
                                f"({i18n.num(pct)}٪ · {i18n.num(int(el))}s)")
        self.current.setText(p["current"][-140:])

    def _on_done(self, p: dict):
        self._set_running(False)
        self.progress.setValue(100)
        self.current.setText("")
        title = t("scan.done") if p["phase"] == "done" else t("scan.cancelled")
        self.status.setText(f"{title} — {self._summary(p)}")
        notify(self, "success" if p["phase"] == "done" else "warning", title, self._summary(p), 6000)
        self.refresh_stats()
        self.indexChanged.emit()


# ====================================================================== search
class CategoryDialog(MessageBoxBase):
    def __init__(self, parent, name: str = "", color: str = "#0d9488", flt: Filter | None = None,
                 with_filter: bool = True):
        super().__init__(parent)
        self.viewLayout.addWidget(SubtitleLabel(t("c.edit") if name else t("c.new")))
        row = QHBoxLayout()
        self.name = LineEdit()
        self.name.setPlaceholderText(t("c.name"))
        self.name.setText(name)
        self.color = ColorPickerButton(QColor(color), t("c.color"))
        row.addWidget(self.name, 1)
        row.addWidget(self.color)
        self.viewLayout.addLayout(row)
        self.panel = None
        if with_filter:
            self.panel = FilterPanel(show_buttons=False)
            if flt:
                self.panel.set_filter(flt)
            area = _scroll(self.panel)
            area.setMinimumHeight(min(520, int(parent.height() * 0.6)) if parent else 480)
            self.viewLayout.addWidget(area)
        self.err = CaptionLabel("")
        self.err.setTextColor("#c42b1c", "#ff99a4")
        self.viewLayout.addWidget(self.err)
        self.yesButton.setText(t("save"))
        self.cancelButton.setText(t("cancel"))
        self.widget.setMinimumWidth(460)

    def validate(self) -> bool:
        if not self.name.text().strip():
            self.err.setText(t("c.name_required"))
            return False
        if self.panel:
            flt, err = self.panel.get_filter()
            if flt is None:
                self.err.setText(err)
                return False
        return True

    def values(self):
        flt = self.panel.get_filter()[0] if self.panel else None
        return self.name.text().strip(), self.color.color.name(), flt


class SearchPage(QWidget):
    categoriesChanged = Signal()

    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.setObjectName("search")
        self.db = db
        lay = QHBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(16)

        side = SimpleCardWidget()
        side.setFixedWidth(320)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(14, 12, 6, 12)
        sl.addWidget(SubtitleLabel(t("f.title")))
        self.panel = FilterPanel()
        sl.addWidget(_scroll(self.panel), 1)
        lay.addWidget(side)

        save_cat = button(t("r.save_category"), FIF.TAG)
        save_cat.clicked.connect(self.save_category)
        self.results = ResultsView(db, extra_buttons=[save_cat])
        lay.addWidget(self.results, 1)
        self.panel.searchRequested.connect(self.run_search)

    def run_search(self):
        flt, err = self.panel.get_filter()
        if flt is None:
            notify(self, "error", t("error"), err)
            return
        self.results.set_filter(flt)

    def save_category(self):
        flt, err = self.panel.get_filter()
        if flt is None:
            notify(self, "error", t("error"), err)
            return
        dlg = CategoryDialog(self.window(), with_filter=False)
        if dlg.exec() and dlg.validate():
            name, color, _ = dlg.values()
            try:
                self.db.save_category(name, flt.to_dict(), color)
                notify(self, "success", t("c.saved"), name)
                self.categoriesChanged.emit()
            except Exception as e:  # noqa: BLE001 - e.g. duplicate name
                notify(self, "error", t("error"), str(e))


# ====================================================================== categories
class CategoriesPage(QWidget):
    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.setObjectName("categories")
        self.db = db
        lay = QHBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(16)

        side = SimpleCardWidget()
        side.setFixedWidth(310)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(14, 12, 14, 12)
        sl.addWidget(SubtitleLabel(t("c.title")))
        sub = CaptionLabel(t("c.subtitle"))
        sub.setWordWrap(True)
        sub.setTextColor("#707070", "#a0a0a0")
        sl.addWidget(sub)
        self.list = ListWidget()
        sl.addWidget(self.list, 1)
        self.empty = BodyLabel(t("c.empty"))
        self.empty.setWordWrap(True)
        sl.addWidget(self.empty)
        new = button(t("c.new"), FIF.ADD, "primary")
        sl.addWidget(new)
        row = QHBoxLayout()
        self.edit_btn = button(t("c.edit"), FIF.EDIT)
        self.del_btn = button(t("c.delete"), FIF.DELETE, "flat")
        row.addWidget(self.edit_btn, 1)
        row.addWidget(self.del_btn, 1)
        sl.addLayout(row)
        lay.addWidget(side)

        self.results = ResultsView(db)
        lay.addWidget(self.results, 1)

        new.clicked.connect(self.new_category)
        self.edit_btn.clicked.connect(self.edit_category)
        self.del_btn.clicked.connect(self.delete_category)
        self.list.currentRowChanged.connect(self._show)
        self.reload()

    def reload(self, select_id: int | None = None):
        cur = self._current()
        select_id = select_id or (cur["id"] if cur else None)
        self.cats = self.db.list_categories()
        self.list.blockSignals(True)
        self.list.clear()
        sel_row = 0
        for i, c in enumerate(self.cats):
            n = search(self.db, Filter.from_dict(c["filter"]), page_size=1).total
            it = QListWidgetItem(f"●  {c['name']}   ({t('c.files', n=i18n.num(n))})")
            it.setForeground(QColor(c["color"] or "#0d9488"))
            self.list.addItem(it)
            if c["id"] == select_id:
                sel_row = i
        self.list.blockSignals(False)
        has = bool(self.cats)
        self.empty.setVisible(not has)
        self.edit_btn.setEnabled(has)
        self.del_btn.setEnabled(has)
        if has:
            self.list.setCurrentRow(sel_row)
            self._show(sel_row)
        else:
            self.results.clear()

    def _current(self):
        row = self.list.currentRow() if hasattr(self, "cats") else -1
        return self.cats[row] if 0 <= row < len(getattr(self, "cats", [])) else None

    def _show(self, row: int):
        if 0 <= row < len(self.cats):
            self.results.set_filter(Filter.from_dict(self.cats[row]["filter"]))

    def new_category(self):
        dlg = CategoryDialog(self.window())
        if dlg.exec() and dlg.validate():
            name, color, flt = dlg.values()
            try:
                cid = self.db.save_category(name, flt.to_dict(), color)
                self.reload(cid)
            except Exception as e:  # noqa: BLE001
                notify(self, "error", t("error"), str(e))

    def edit_category(self):
        c = self._current()
        if not c:
            return
        dlg = CategoryDialog(self.window(), c["name"], c["color"] or "#0d9488", Filter.from_dict(c["filter"]))
        if dlg.exec() and dlg.validate():
            name, color, flt = dlg.values()
            try:
                self.db.save_category(name, flt.to_dict(), color, cat_id=c["id"])
                self.reload(c["id"])
            except Exception as e:  # noqa: BLE001
                notify(self, "error", t("error"), str(e))

    def delete_category(self):
        c = self._current()
        if c and confirm(self, t("c.delete"), t("c.confirm_delete", name=c["name"])):
            self.db.delete_category(c["id"])
            self.reload()


# ====================================================================== history
class HistoryPage(Page):
    filesChanged = Signal()

    def __init__(self, db: Database, parent=None):
        super().__init__("history", t("h.title"), parent=parent)
        self.db = db
        top = QHBoxLayout()
        top.addStretch(1)
        ref = button(t("h.refresh"), FIF.SYNC, "flat")
        ref.clicked.connect(self.reload)
        top.addWidget(ref)
        self.root.addLayout(top)
        self.table = TableWidget()
        self.table.setBorderVisible(True)
        self.table.setBorderRadius(8)
        cols = [t("h.when"), t("h.op"), t("h.count"), t("h.status"), ""]
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.root.addWidget(self.table, 1)
        self.reload()

    def reload(self):
        bs = fileops.batches(self.db)
        self.table.setRowCount(len(bs))
        for i, b in enumerate(bs):
            self.table.setItem(i, 0, QTableWidgetItem(i18n.date(b["ts"], True)))
            self.table.setItem(i, 1, QTableWidgetItem(t(f"t.op_{b['op']}")))
            self.table.setItem(i, 2, QTableWidgetItem(i18n.num(b["n"])))
            self.table.setItem(i, 3, QTableWidgetItem(t("h.undone") if b["undone"] else t("h.active")))
            btn = button(t("h.undo"), FIF.RETURN, "flat")
            btn.setEnabled(not b["undone"])
            btn.clicked.connect(lambda _=False, batch=b["batch"]: self.undo(batch))
            self.table.setCellWidget(i, 4, btn)

    def undo(self, batch: str):
        if not confirm(self, t("h.undo"), t("h.confirm")):
            return
        res = fileops.undo(self.db, batch)
        notify(self, "success" if not res.failed else "warning", t("done"),
               t("t.done", ok=i18n.num(res.ok), failed=i18n.num(len(res.failed))))
        self.reload()
        self.filesChanged.emit()


# ====================================================================== settings
class SettingsPage(Page):
    themeChanged = Signal(str)
    indexCleared = Signal()

    def __init__(self, db: Database, settings: Settings, parent=None):
        super().__init__("settings", t("nav.settings"), parent=parent)
        self.db, self.s = db, settings
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(0, 0, 12, 0)
        lay.setSpacing(12)

        self._advanced: list[QWidget] = []   # shown only when "Advanced settings" is on

        def card(title, advanced=False):
            c = SimpleCardWidget()
            g = QGridLayout(c)
            g.setContentsMargins(18, 14, 18, 14)
            g.setHorizontalSpacing(16)
            g.setVerticalSpacing(10)
            g.addWidget(StrongBodyLabel(title), 0, 0, 1, 2)
            lay.addWidget(c)
            if advanced:
                self._advanced.append(c)
            return g

        def add(g, label, w, advanced=False):
            r = g.rowCount()
            lab = BodyLabel(label)
            lab.setWordWrap(True)
            g.addWidget(lab, r, 0)
            g.addWidget(w, r, 1, alignment=Qt.AlignLeading | Qt.AlignVCenter)
            if advanced:
                self._advanced += [lab, w]

        g = card(t("s.appearance"))
        self.lang = ComboBox()
        self.lang.addItem("فارسی", userData="fa")
        self.lang.addItem("English", userData="en")
        self.lang.addItem("کوردی (سۆرانی)", userData="ckb")
        self.lang.setMinimumWidth(200)
        self.lang.setCurrentIndex(max(0, self.lang.findData(settings.language)))
        add(g, t("s.language"), self.lang)
        self.theme = ComboBox()
        for k in ("auto", "light", "dark"):
            self.theme.addItem(t(f"s.theme.{k}"), userData=k)
        self.theme.setMinimumWidth(200)
        self.theme.setCurrentIndex(["auto", "light", "dark"].index(settings.theme)
                                   if settings.theme in ("auto", "light", "dark") else 0)
        self.theme.currentIndexChanged.connect(lambda: self.themeChanged.emit(self.theme.currentData()))
        add(g, t("s.theme"), self.theme)

        g = card(t("s.reading"))
        self.ocr = SwitchButton()
        self.ocr.setOnText(t("yes"))
        self.ocr.setOffText(t("no"))
        self.ocr.setChecked(settings.ocr_enabled)
        add(g, t("s.ocr"), self.ocr)
        self.ocr_pages = SpinBox()
        self.ocr_pages.setLayoutDirection(Qt.LeftToRight)
        self.ocr_pages.setMinimumWidth(150)
        self.ocr_pages.setRange(1, 1000)
        self.ocr_pages.setValue(settings.max_pdf_ocr_pages)
        add(g, t("s.ocr_pages"), self.ocr_pages, advanced=True)
        self.max_mb = SpinBox()
        self.max_mb.setLayoutDirection(Qt.LeftToRight)
        self.max_mb.setMinimumWidth(150)
        self.max_mb.setRange(1, 10000)
        self.max_mb.setValue(settings.max_file_mb)
        add(g, t("s.max_mb"), self.max_mb, advanced=True)
        self.workers = SpinBox()
        self.workers.setLayoutDirection(Qt.LeftToRight)
        self.workers.setMinimumWidth(150)
        self.workers.setRange(1, 16)
        self.workers.setValue(settings.workers)
        add(g, t("s.workers"), self.workers, advanced=True)

        g = card(t("s.advanced"))
        self.advanced = SwitchButton()
        self.advanced.setOnText(t("yes"))
        self.advanced.setOffText(t("no"))
        self.advanced.checkedChanged.connect(self._show_advanced)
        add(g, "", self.advanced)

        c = SimpleCardWidget()
        self._advanced.append(c)
        v = QVBoxLayout(c)
        v.setContentsMargins(18, 14, 18, 14)
        v.addWidget(StrongBodyLabel(t("s.excludes")))
        self.excludes = PlainTextEdit()
        self.excludes.setPlainText("\n".join(settings.excludes))
        self.excludes.setFixedHeight(120)
        v.addWidget(self.excludes)
        v.addWidget(StrongBodyLabel(t("s.names")))
        self.names = PlainTextEdit()
        self.names.setPlainText("\n".join(settings.person_names))
        self.names.setFixedHeight(120)
        v.addWidget(self.names)
        hint = CaptionLabel(t("s.names_hint"))
        hint.setTextColor("#707070", "#a0a0a0")
        v.addWidget(hint)
        lay.addWidget(c)

        g = card(t("s.data"), advanced=True)
        path = CaptionLabel(str(data_dir()))
        path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        add(g, t("s.db_path"), path, advanced=True)
        clear = button(t("s.clear_index"), FIF.DELETE)
        clear.clicked.connect(self.clear_index)
        add(g, "", clear, advanced=True)

        g = card(t("s.about"), advanced=True)
        about = BodyLabel(f"{APP_TITLE_FA} — {APP_TITLE_EN}\nv{APP_VERSION}")
        add(g, "", about, advanced=True)
        lay.addStretch(1)
        self._show_advanced(False)

        self.root.addWidget(_scroll(body), 1)
        save = button(t("s.save"), FIF.SAVE, "primary")
        save.clicked.connect(self.save)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(save)
        self.root.addLayout(row)

    def _show_advanced(self, on: bool):
        for w in self._advanced:
            w.setVisible(on)

    def save(self):
        lang_changed = self.lang.currentData() != self.s.language
        self.s.language = self.lang.currentData()
        self.s.theme = self.theme.currentData()
        self.s.ocr_enabled = self.ocr.isChecked()
        self.s.max_pdf_ocr_pages = self.ocr_pages.value()
        self.s.max_file_mb = self.max_mb.value()
        self.s.workers = self.workers.value()
        self.s.excludes = [x.strip() for x in self.excludes.toPlainText().splitlines() if x.strip()]
        self.s.person_names = [x.strip() for x in self.names.toPlainText().splitlines() if x.strip()]
        self.s.save()
        notify(self, "success", t("s.saved"), t("s.restart") if lang_changed else "", 5000)
        if lang_changed and confirm(self, t("s.restart_title"), t("s.restart_ask")):
            restart_app()

    def clear_index(self):
        if confirm(self, t("s.clear_index"), t("s.clear_confirm")):
            for tbl in ("entities", "fts", "files"):
                self.db.execute(f"DELETE FROM {tbl}")
            self.db.commit()
            self.indexCleared.emit()

