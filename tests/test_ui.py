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
