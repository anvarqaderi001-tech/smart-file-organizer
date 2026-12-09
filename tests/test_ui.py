"""Smoke test for the graphical interface (runs headless)."""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("qfluentwidgets")

from app.config import Settings  # noqa: E402
from app.core.db import Database  # noqa: E402
from app.core.search import Filter  # noqa: E402
from tests.make_samples import make_all  # noqa: E402


@pytest.mark.parametrize("lang", ["fa", "en"])
def test_window_scan_search_categories(tmp_path, lang, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))
    from app.ui.main_window import MainWindow, setup_app
    files = make_all(tmp_path / "docs")
    s = Settings(roots=[str(tmp_path / "docs")], language=lang, workers=2)
    app = setup_app(s)
    db = Database(tmp_path / "index.db")
    w = MainWindow(db, s)

    # scan through the home page worker
    w.home.start_scan(False)
    assert w.home.worker.wait(60000)
    app.processEvents()
    assert db.stats()["files"] == len(files)
    w.home.refresh_stats()

    # search page: 20 per page, selection survives
    w.search.panel.text.setText("قرارداد")
    w.search.run_search()
    rv = w.search.results
    assert rv.total >= 2 and rv.table.rowCount() == rv.total
    rv.select_all()
    assert len(rv.selected) == rv.total

    # invalid date is rejected
    w.search.panel.mod_from.setText("abc")
    flt, err = w.search.panel.get_filter()
    assert flt is None and err
    w.search.panel.mod_from.setText("1402/01/01")
    flt, _ = w.search.panel.get_filter()
    assert flt.modified_from == "2023-03-21"

    # categories page lists saved categories and shows their files
    db.save_category("x", Filter(kinds=["excel"]).to_dict(), "#ff0000")
    w.categories.reload()
    assert w.categories.list.count() == 1
    assert w.categories.results.total == 1

    w.history.reload()
    w.close()
    db.close()


def _window(tmp_path, monkeypatch, lang="en"):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))
    from app.ui.main_window import MainWindow, setup_app
    s = Settings(language=lang, workers=2, welcome_done=True)
    app = setup_app(s)
    db = Database(tmp_path / "index.db")
    return app, db, s, MainWindow(db, s)


def test_assistant_find_and_copy(tmp_path, monkeypatch):
    app, db, s, w = _window(tmp_path, monkeypatch)
    make_all(tmp_path / "docs")
    a = w.assistant
    assert w.stackedWidget.currentWidget() is a                      # opens on the assistant

    a.next()                                                          # nothing chosen yet
    assert a.step == 0
    a._add_place(str(tmp_path / "docs"))
    a.next()
    assert a.step == 1
    a.kind_boxes["word"].click()                                      # a type replaces "all"
    assert a.selected_kinds() == ["word"] and not a.kind_boxes["all"].isChecked()
    a.kind_boxes["word"].click()                                      # none left -> back to "all"
    assert a.selected_kinds() == []
    a.kind_boxes["word"].click()
    a.keyword.setText("قرارداد")
    a.m_text.setChecked(True)
    assert a.needs_text()
    a.next()
    a.a_copy.setChecked(True)
    a.next()                                                          # no destination yet
    assert a.step == 2
    out = tmp_path / "out"
    a.dest.setText(str(out))
    a.by_kind.setChecked(True)
    a.next()
    assert a.step == 3 and a.worker.wait(60000)
    app.processEvents()
    assert a.results.total == 1 and a.run_btn.isEnabled()
    assert db.query("SELECT deep FROM files")[0]["deep"] == 1         # text was read for the word search

    from app.ui import assistant as A
    monkeypatch.setattr(A, "confirm", lambda *args, **kw: True)
    a.run_action()
    for wk in list(a.__dict__["_workers"]):
        assert wk.wait(30000)
    app.processEvents()
    assert (out / "Word" / "قرارداد.docx").exists()
    assert w.history.table.rowCount() == 1
    w.close()
    db.close()


def test_assistant_name_search_is_fast_and_other_files_stay(tmp_path, monkeypatch):
    app, db, s, w = _window(tmp_path, monkeypatch, "fa")
    make_all(tmp_path / "docs")
    s.roots.append(str(tmp_path / "docs"))
    w.home.start_scan(False)
    assert w.home.worker.wait(60000)
    total = db.stats()["files"]
    a = w.assistant
    a._add_place(str(tmp_path / "docs"))
    a.keyword.setText("report")
    a.m_name.setChecked(True)
    assert not a.needs_text()
    a.kind_boxes["powerpoint"].click()
    a.go(2)
    a.next()
    assert a.worker.wait(60000)
    app.processEvents()
    assert a.results.total == 1                                        # report.pptx only
    assert db.stats()["files"] == total                                # nothing else dropped from the index
    w.close()
    db.close()


def test_kurdish_window_and_simple_settings(tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from app import i18n
    app, db, s, w = _window(tmp_path, monkeypatch, "ckb")
    try:
        assert i18n.is_rtl() and app.layoutDirection() == Qt.RightToLeft
        assert w.windowTitle() == "ڕێکخەری زیرەکی فایل"
        sp = w.settings_page
        assert sp.lang.currentData() == "ckb"
        assert all(x.isHidden() for x in sp._advanced)                 # advanced settings start hidden
        sp.advanced.setChecked(True)
        assert not any(x.isHidden() for x in sp._advanced)
    finally:
        w.close()
        db.close()
        i18n.set_language("fa")


def test_welcome_dialog_choice():
    from app.ui.welcome import WelcomeDialog
    d = WelcomeDialog()
    assert d.choice is None and set(d.buttons) == {"fa", "en", "ckb"}
    d.pick("ckb")
    assert d.choice == "ckb" and d.buttons["ckb"].isChecked() and not d.buttons["fa"].isChecked()
    d.close()
