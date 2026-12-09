"""Results table (20 per page) with selection across pages, preview, copy/move and export."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QFileDialog, QHBoxLayout, QHeaderView,
                               QSplitter, QTableWidgetItem, QVBoxLayout, QWidget)
from qfluentwidgets import (Action, BodyLabel, CaptionLabel, CheckBox, ComboBox, FluentIcon as FIF,
                            MessageBoxBase, PlainTextEdit, RoundMenu, SimpleCardWidget,
                            StrongBodyLabel, SubtitleLabel, TableWidget, ToolButton, isDarkTheme)

from app import i18n
from app.core import entities as E
from app.core import exporters, fileops
from app.core.db import Database
from app.core.search import PAGE_SIZE, Filter, all_ids, search
from app.i18n import t
from app.ui.common import FuncWorker, button, confirm, keep, notify, open_folder, open_path, radio

KIND_COLORS = {"word": "#2b579a", "excel": "#217346", "pdf": "#d13438", "image": "#8764b8",
               "powerpoint": "#c43e1c", "text": "#5c6b7a", "other": "#7a7a7a",
               "video": "#0f766e", "audio": "#b45309", "archive": "#6b7280"}


# ====================================================================== dialogs
class ExportDialog(MessageBoxBase):
    def __init__(self, parent, n_selected: int, n_total: int):
        super().__init__(parent)
        self.viewLayout.addWidget(SubtitleLabel(t("x.title")))

        self.viewLayout.addWidget(StrongBodyLabel(t("x.format")))
        self.fmt = ComboBox()
        for label, ext in (("Excel (.xlsx)", ".xlsx"), ("Word (.docx)", ".docx"), ("PDF (.pdf)", ".pdf")):
            self.fmt.addItem(label, userData=ext)
        self.viewLayout.addWidget(self.fmt)

        self.viewLayout.addWidget(StrongBodyLabel(t("x.scope")))
        self.scope_sel = radio(t("x.scope_sel", n=i18n.num(n_selected)))
        self.scope_all = radio(t("x.scope_all", n=i18n.num(n_total)))
        grp = QButtonGroup(self)
        grp.addButton(self.scope_sel.radio)
        grp.addButton(self.scope_all.radio)
        (self.scope_sel if n_selected else self.scope_all).setChecked(True)
        self.scope_sel.setEnabled(n_selected > 0)
        self.viewLayout.addWidget(self.scope_sel)
        self.viewLayout.addWidget(self.scope_all)

        self.viewLayout.addWidget(StrongBodyLabel(t("x.fields")))
        self.type_boxes = {}
        row = QHBoxLayout()
        for tp in E.ENTITY_TYPES:
            cb = CheckBox(t(f"e.{tp}"))
            cb.setChecked(True)
            self.type_boxes[tp] = cb
            row.addWidget(cb)
        self.viewLayout.addLayout(row)
        self.with_text = CheckBox(t("x.text"))
        self.viewLayout.addWidget(self.with_text)

        self.yesButton.setText(t("x.title"))
        self.cancelButton.setText(t("cancel"))
        self.widget.setMinimumWidth(560)

    def values(self):
        return (self.fmt.currentData(), self.scope_sel.isChecked(),
                [tp for tp, cb in self.type_boxes.items() if cb.isChecked()], self.with_text.isChecked())


# ====================================================================== preview
class PreviewPane(SimpleCardWidget):
    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        head = QHBoxLayout()
        self.title = StrongBodyLabel(t("p.title"))
        self.title.setWordWrap(True)
        self.open_btn = ToolButton(FIF.LINK)
        self.open_btn.setToolTip(t("r.open"))
        self.folder_btn = ToolButton(FIF.FOLDER)
        self.folder_btn.setToolTip(t("r.open_folder"))
        head.addWidget(self.title, 1)
        head.addWidget(self.open_btn)
        head.addWidget(self.folder_btn)
        lay.addLayout(head)
        self.meta = CaptionLabel("")
        self.meta.setWordWrap(True)
        lay.addWidget(self.meta)
        self.entities = BodyLabel("")
        self.entities.setWordWrap(True)
        self.entities.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.entities)
        self.text = PlainTextEdit()
        self.text.setReadOnly(True)
        lay.addWidget(self.text, 1)
        self.path = ""
        self.open_btn.clicked.connect(lambda: self.path and open_path(self.path))
        self.folder_btn.clicked.connect(lambda: self.path and open_folder(self.path))
        self.show_file(None)

    def show_file(self, file_id: int | None):
        f = self.db.get_file(file_id) if file_id else None
        self.open_btn.setEnabled(f is not None)
        self.folder_btn.setEnabled(f is not None)
        if f is None:
            self.path = ""
            self.title.setText(t("p.title"))
            self.meta.setText(t("p.none"))
            self.entities.setText("")
            self.text.setPlainText("")
            return
        self.path = f["path"]
        self.title.setText(f["name"])
        meta = [t(f"kind.{f['kind']}"), i18n.size(f["size"]), i18n.date(f["mtime"], True), f["folder"]]
        if f["ocr_used"]:
            meta.append(t("p.ocr"))
        if f["error"]:
            meta.append(f"{t('p.error')}: {f['error']}")
        self.meta.setText(" · ".join(meta))
        groups: dict[str, list[str]] = {}
        for e in self.db.get_entities(file_id):
            groups.setdefault(e["type"], []).append(e["value"])
        accent = "#2dd4bf" if isDarkTheme() else "#0d9488"
        html = "<br>".join(
            f"<b style='color:{accent}'>{t('e.' + tp)}:</b> " + " ، ".join(dict.fromkeys(v[:15]))
            for tp, v in groups.items())
        self.entities.setText(html)
        txt = self.db.get_text(file_id)
        self.text.setPlainText(txt[:200_000] if txt else t("p.no_text"))


# ====================================================================== results
class ResultsView(QWidget):
    """Shows search results for a Filter. Selection survives paging."""
    changed = Signal()  # files moved -> other views may refresh

    def __init__(self, db: Database, parent=None, extra_buttons: list[QWidget] | None = None):
        super().__init__(parent)
        self.db = db
        self.flt = Filter()
        self.page = 1
        self.pages = 1
        self.total = 0
        self.sort = "mtime"
        self.selected: set[int] = set()
        self._ids_on_page: list[int] = []
        self._filling = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        # ---- toolbar
        bar = QHBoxLayout()
        self.count = StrongBodyLabel("")
        self.sel_label = CaptionLabel("")
        bar.addWidget(self.count)
        bar.addSpacing(8)
        bar.addWidget(self.sel_label)
        bar.addStretch(1)
        bar.addWidget(BodyLabel(t("r.sort")))
        self.sort_box = ComboBox()
        for key in ("mtime", "name", "size", "kind"):
            self.sort_box.addItem(t(f"r.sort.{key}"), userData=key)
        self.sort_box.setMinimumWidth(130)
        self.sort_box.currentIndexChanged.connect(self._sort_changed)
        bar.addWidget(self.sort_box)
        lay.addLayout(bar)

        actions = QHBoxLayout()
        self.btn_page = button(t("r.select_page"), FIF.CHECKBOX, "flat")
        self.btn_all = button(t("r.select_all"), FIF.ACCEPT, "flat")
        self.btn_clear = button(t("r.clear_sel"), FIF.CLEAR_SELECTION, "flat")
        self.btn_copy = button(t("r.copy"), FIF.COPY)
        self.btn_move = button(t("r.move"), FIF.MOVE)
        self.btn_export = button(t("r.export"), FIF.SAVE_AS if hasattr(FIF, "SAVE_AS") else FIF.SAVE, "primary")
        for b in (self.btn_page, self.btn_all, self.btn_clear):
            actions.addWidget(b)
        actions.addStretch(1)
        for b in (extra_buttons or []) + [self.btn_copy, self.btn_move, self.btn_export]:
            actions.addWidget(b)
        lay.addLayout(actions)
        self.btn_page.clicked.connect(self.select_page)
        self.btn_all.clicked.connect(self.select_all)
        self.btn_clear.clicked.connect(self.clear_selection)
        self.btn_copy.clicked.connect(lambda: self.transfer("copy"))
        self.btn_move.clicked.connect(lambda: self.transfer("move"))
        self.btn_export.clicked.connect(self.export)

        # ---- table + preview
        split = QSplitter(Qt.Horizontal)
        self.table = TableWidget()
        self.table.setBorderVisible(True)
        self.table.setBorderRadius(8)
        self.table.setWordWrap(False)
        cols = ["", t("r.name"), t("r.kind"), t("r.size"), t("r.modified"), t("r.snippet")]
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 44)
        self.table.setColumnWidth(1, 220)
        self.table.setColumnWidth(2, 76)
        self.table.setColumnWidth(3, 92)
        self.table.setColumnWidth(4, 96)
        hh.setStretchLastSection(True)
        self.table.itemChanged.connect(self._item_changed)
        self.table.currentCellChanged.connect(lambda r, *_: self._preview_row(r))
        self.table.cellDoubleClicked.connect(self._open_row)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._menu)
        self.preview = PreviewPane(db)
        split.addWidget(self.table)
        split.addWidget(self.preview)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        split.setSizes([720, 380])
        split.setChildrenCollapsible(False)
        self.preview.setMinimumWidth(300)
        lay.addWidget(split, 1)

        # ---- pager
        pager = QHBoxLayout()
        pager.addStretch(1)
        self.prev_btn = button(t("r.prev"), FIF.LEFT_ARROW if not i18n.is_rtl() else FIF.RIGHT_ARROW)
        self.next_btn = button(t("r.next"), FIF.RIGHT_ARROW if not i18n.is_rtl() else FIF.LEFT_ARROW)
        self.page_label = BodyLabel("")
        self.prev_btn.clicked.connect(lambda: self.go(self.page - 1))
        self.next_btn.clicked.connect(lambda: self.go(self.page + 1))
        pager.addWidget(self.prev_btn)
        pager.addSpacing(12)
        pager.addWidget(self.page_label)
        pager.addSpacing(12)
        pager.addWidget(self.next_btn)
        pager.addStretch(1)
        lay.addLayout(pager)
        self._update_labels()

    # ------------------------------------------------------------ data
    def set_filter(self, flt: Filter):
        self.flt = flt
        self.selected.clear()
        self.go(1)

    def refresh(self):
        if self.flt is not None:
            self.go(self.page)

    def clear(self):
        """Show nothing (e.g. no category selected)."""
        self.flt = None
        self.selected.clear()
        self.page = self.pages = 1
        self.total = 0
        self._fill([])
        self._update_labels()

    def go(self, page: int):
        if self.flt is None:
            return
        res = search(self.db, self.flt, page=page, page_size=PAGE_SIZE, sort=self.sort)
        self.page, self.pages, self.total = res.page, res.pages, res.total
        self._fill(res.rows)
        self._update_labels()

    def _fill(self, rows: list[dict]):
        self._filling = True
        self.table.setRowCount(len(rows))
        self._ids_on_page = [r["id"] for r in rows]
        for i, r in enumerate(rows):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            chk.setCheckState(Qt.Checked if r["id"] in self.selected else Qt.Unchecked)
            self.table.setItem(i, 0, chk)
            name = QTableWidgetItem(r["name"])
            name.setToolTip(r["path"])
            self.table.setItem(i, 1, name)
            kind = QTableWidgetItem(t(f"kind.{r['kind']}"))
            kind.setForeground(QColor(KIND_COLORS.get(r["kind"], "#777")))
            self.table.setItem(i, 2, kind)
            self.table.setItem(i, 3, QTableWidgetItem(i18n.size(r["size"])))
            self.table.setItem(i, 4, QTableWidgetItem(i18n.date(r["mtime"])))
            snip = QTableWidgetItem(r.get("snippet", "").replace("\n", " "))
            snip.setToolTip(r.get("snippet", "")[:500])
            self.table.setItem(i, 5, snip)
        self._filling = False
        if rows:
            self.table.selectRow(0)
            self._preview_row(0)
        else:
            self.preview.show_file(None)

    def _update_labels(self):
        self.count.setText(t("r.count", total=i18n.num(self.total), page=i18n.num(self.page),
                             pages=i18n.num(self.pages)) if self.total else t("r.empty"))
        self.sel_label.setText(t("r.selected", n=i18n.num(len(self.selected))) if self.selected else "")
        self.page_label.setText(f"{i18n.num(self.page)} / {i18n.num(self.pages)}")
        self.prev_btn.setEnabled(self.page > 1)
        self.next_btn.setEnabled(self.page < self.pages)

    # ------------------------------------------------------------ selection
    def _item_changed(self, item: QTableWidgetItem):
        if self._filling or item.column() != 0:
            return
        fid = self._ids_on_page[item.row()]
        if item.checkState() == Qt.Checked:
            self.selected.add(fid)
        else:
            self.selected.discard(fid)
        self._update_labels()

    def _set_checks(self):
        self._filling = True
        for i, fid in enumerate(self._ids_on_page):
            self.table.item(i, 0).setCheckState(Qt.Checked if fid in self.selected else Qt.Unchecked)
        self._filling = False
        self._update_labels()

    def select_page(self):
        self.selected.update(self._ids_on_page)
        self._set_checks()

    def select_all(self):
        if self.flt is None:
            return
        self.selected.update(all_ids(self.db, self.flt))
        self._set_checks()

    def clear_selection(self):
        self.selected.clear()
        self._set_checks()

    def _sort_changed(self):
        self.sort = self.sort_box.currentData()
        self.go(1)

    # ------------------------------------------------------------ row actions
    def _row_file(self, row: int):
        if 0 <= row < len(self._ids_on_page):
            return self.db.get_file(self._ids_on_page[row])
        return None

    def _preview_row(self, row: int):
        if 0 <= row < len(self._ids_on_page):
            self.preview.show_file(self._ids_on_page[row])

    def _open_row(self, row: int, _col: int):
        f = self._row_file(row)
        if f:
            open_path(f["path"])

    def _menu(self, pos):
        row = self.table.rowAt(pos.y())
        f = self._row_file(row)
        if not f:
            return
        m = RoundMenu(parent=self)
        m.addAction(Action(FIF.LINK, t("r.open"), triggered=lambda: open_path(f["path"])))
        m.addAction(Action(FIF.FOLDER, t("r.open_folder"), triggered=lambda: open_folder(f["path"])))
        m.exec(self.table.viewport().mapToGlobal(pos))

    # ------------------------------------------------------------ copy / move
    def transfer(self, mode: str):
        if not self.selected:
            notify(self, "warning", t("r.no_selection"))
            return
        dest = QFileDialog.getExistingDirectory(self, t(f"t.title_{mode}"))
        if not dest:
            return
        if not confirm(self, t(f"t.title_{mode}"),
                       t("t.confirm", n=i18n.num(len(self.selected)), op=t(f"t.op_{mode}"), dest=dest)):
            return
        ids = sorted(self.selected)
        self.setEnabled(False)
        w = FuncWorker(fileops.transfer, self.db, ids, dest, mode)

        def done(res):
            self.setEnabled(True)
            kind = "success" if not res.failed else "warning"
            notify(self, kind, t("done"), t("t.done", ok=i18n.num(res.ok), failed=i18n.num(len(res.failed)))
                   + "\n" + t("t.undo_hint"), 6000)
            if mode == "move":
                self.selected.clear()
                self.refresh()
                self.changed.emit()

        def fail(msg):
            self.setEnabled(True)
            notify(self, "error", t("error"), msg)
        w.ok.connect(done)
        w.failed.connect(fail)
        keep(self, w)

    # ------------------------------------------------------------ export
    def export(self):
        if not self.total:
            notify(self, "warning", t("r.empty"))
            return
        dlg = ExportDialog(self.window(), len(self.selected), self.total)
        if not dlg.exec():
            return
        ext, only_sel, types, with_text = dlg.values()
        ids = sorted(self.selected) if only_sel else all_ids(self.db, self.flt)
        path, _ = QFileDialog.getSaveFileName(self, t("x.title"), str(Path.home() / f"{t('x.report_title')}{ext}"),
                                              f"*{ext}")
        if not path:
            return
        if not path.lower().endswith(ext):
            path += ext
        self.btn_export.setEnabled(False)
        w = FuncWorker(exporters.export, self.db, ids, path, types, with_text)

        def done(p):
            self.btn_export.setEnabled(True)
            notify(self, "success", t("x.done"), p, 6000)
            open_path(p)

        def fail(msg):
            self.btn_export.setEnabled(True)
            notify(self, "error", t("error"), msg)
        w.ok.connect(done)
        w.failed.connect(fail)
        keep(self, w)
