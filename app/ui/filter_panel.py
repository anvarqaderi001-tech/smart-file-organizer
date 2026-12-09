"""Filter form used by the search page and the category editor."""
from __future__ import annotations

import re

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFileDialog, QGridLayout, QHBoxLayout, QVBoxLayout, QWidget
from qfluentwidgets import (BodyLabel, CaptionLabel, CheckBox, ComboBox, FluentIcon as FIF, LineEdit,
                            StrongBodyLabel, ToolButton)

from app.core.search import Filter
from app.core.textnorm import normalize
from app.i18n import parse_date, t
from app.ui.common import button

KINDS = ["word", "excel", "pdf", "image", "powerpoint", "video", "audio", "archive", "text", "other"]


def _line(ph: str = "") -> LineEdit:
    e = LineEdit()
    e.setPlaceholderText(ph)
    e.setClearButtonEnabled(True)
    return e


class FilterPanel(QWidget):
    searchRequested = Signal()

    def __init__(self, parent=None, show_buttons: bool = True):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 0, 10, 0)
        lay.setSpacing(8)

        def section(title):
            lab = StrongBodyLabel(title)
            lab.setContentsMargins(0, 8, 0, 0)
            lay.addWidget(lab)

        def field(label, w):
            lay.addWidget(BodyLabel(label))
            lay.addWidget(w)

        def pair(label, a, b):
            lay.addWidget(BodyLabel(label))
            row = QHBoxLayout()
            row.addWidget(a)
            row.addWidget(b)
            lay.addLayout(row)

        # --- general
        self.text = _line(t("f.text.ph"))
        self.text.returnPressed.connect(self.searchRequested)
        field(t("f.text"), self.text)
        self.filename = _line()
        self.filename.returnPressed.connect(self.searchRequested)
        field(t("f.filename"), self.filename)

        lay.addWidget(BodyLabel(t("f.kinds")))
        grid = QGridLayout()
        self.kind_boxes: dict[str, CheckBox] = {}
        for i, k in enumerate(KINDS):
            cb = CheckBox(t(f"kind.{k}"))
            self.kind_boxes[k] = cb
            grid.addWidget(cb, i // 2, i % 2)
        lay.addLayout(grid)

        lay.addWidget(BodyLabel(t("f.folder")))
        row = QHBoxLayout()
        self.folder = _line()
        browse = ToolButton(FIF.FOLDER)
        browse.clicked.connect(self._browse)
        row.addWidget(self.folder)
        row.addWidget(browse)
        lay.addLayout(row)

        self.mod_from, self.mod_to = _line(t("f.from")), _line(t("f.to"))
        pair(t("f.modified"), self.mod_from, self.mod_to)
        hint = CaptionLabel(t("f.date.ph"))
        hint.setTextColor("#808080", "#a0a0a0")
        lay.addWidget(hint)

        # --- extracted data
        section(t("f.extracted"))
        hint2 = CaptionLabel(t("f.any_ph"))
        hint2.setWordWrap(True)
        hint2.setTextColor("#808080", "#a0a0a0")
        lay.addWidget(hint2)
        self.national_code = _line()
        field(t("f.national_code"), self.national_code)
        self.phone = _line()
        field(t("f.phone"), self.phone)
        self.person = _line()
        field(t("f.person"), self.person)
        self.email = _line()
        field(t("f.email"), self.email)

        self.has_amount = CheckBox(t("f.has_amount"))
        lay.addWidget(self.has_amount)
        self.amount_min, self.amount_max = _line(t("f.min")), _line(t("f.max"))
        pair(t("f.amount"), self.amount_min, self.amount_max)

        self.has_date = CheckBox(t("f.has_date"))
        lay.addWidget(self.has_date)
        self.date_from, self.date_to = _line(t("f.from")), _line(t("f.to"))
        pair(t("f.text_date"), self.date_from, self.date_to)

        section(t("f.match"))
        self.match = ComboBox()
        self.match.addItems([t("f.match_all"), t("f.match_any")])
        lay.addWidget(self.match)

        if show_buttons:
            row = QHBoxLayout()
            self.search_btn = button(t("f.search"), FIF.SEARCH, "primary")
            self.search_btn.clicked.connect(self.searchRequested)
            clear = button(t("f.clear"), FIF.ERASE_TOOL)
            clear.clicked.connect(self.clear)
            row.addWidget(self.search_btn, 1)
            row.addWidget(clear)
            lay.addSpacing(6)
            lay.addLayout(row)
        lay.addStretch(1)

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, t("f.folder"))
        if d:
            self.folder.setText(d)

    # ------------------------------------------------------------ read / write
    def get_filter(self) -> tuple[Filter | None, str]:
        """Returns (filter, error message)."""
        dates = {}
        for name in ("mod_from", "mod_to", "date_from", "date_to"):
            raw = getattr(self, name).text()
            iso = parse_date(raw)
            if iso is None:
                return None, t("f.bad_date", v=raw)
            dates[name] = iso

        def amount(w):
            s = re.sub(r"[,\s]", "", normalize(w.text()))
            try:
                return float(s) if s else None
            except ValueError:
                return None

        flt = Filter(
            text=self.text.text().strip(),
            filename=self.filename.text().strip(),
            kinds=[k for k, cb in self.kind_boxes.items() if cb.isChecked()],
            folder=self.folder.text().strip(),
            modified_from=dates["mod_from"], modified_to=dates["mod_to"],
            national_code=self.national_code.text().strip(),
            phone=self.phone.text().strip(),
            person=self.person.text().strip(),
            email=self.email.text().strip(),
            has_amount=self.has_amount.isChecked(),
            amount_min=amount(self.amount_min), amount_max=amount(self.amount_max),
            has_date=self.has_date.isChecked(),
            date_from=dates["date_from"], date_to=dates["date_to"],
            match_any=self.match.currentIndex() == 1,
        )
        return flt, ""

    def set_filter(self, f: Filter):
        self.text.setText(f.text)
        self.filename.setText(f.filename)
        for k, cb in self.kind_boxes.items():
            cb.setChecked(k in f.kinds)
        self.folder.setText(f.folder)
        self.mod_from.setText(f.modified_from)
        self.mod_to.setText(f.modified_to)
        self.national_code.setText(f.national_code)
        self.phone.setText(f.phone)
        self.person.setText(f.person)
        self.email.setText(f.email)
        self.has_amount.setChecked(f.has_amount)
        self.amount_min.setText("" if f.amount_min is None else f"{f.amount_min:.0f}")
        self.amount_max.setText("" if f.amount_max is None else f"{f.amount_max:.0f}")
        self.has_date.setChecked(f.has_date)
        self.date_from.setText(f.date_from)
        self.date_to.setText(f.date_to)
        self.match.setCurrentIndex(1 if f.match_any else 0)

    def clear(self):
        self.set_filter(Filter())

