"""End-to-end tests for the core engine. Run:  python -m pytest -q"""
from __future__ import annotations

import pytest

from app.config import Settings
from app.core import entities as E
from app.core import fileops
from app.core.db import Database
from app.core.extractors import extract
from app.core.scanner import Scanner
from app.core.search import Filter, all_ids, extract_table, search
from tests.make_samples import make_all


# ---------------------------------------------------------------- entities
def test_national_code_checksum():
    assert E.valid_national_code("0499370899")
    assert not E.valid_national_code("0499370898")
    assert not E.valid_national_code("1111111111")


def test_entities_persian_digits_and_units():
    text = "آقای حسن کریمی کد ملی ۰۴۹۹۳۷۰۸۹۹ موبایل ۰۹۱۲-۳۴۵-۶۷۸۹ مبلغ ۲ میلیون تومان تاریخ ۱۴۰۲/۰۱/۰۱"
    ents = E.extract_entities(text)
    by = {}
    for e in ents:
        by.setdefault(e.type, []).append(e)
    assert by[E.NATIONAL_CODE][0].norm == "0499370899"
    assert by[E.PHONE][0].norm == "09123456789"
    assert by[E.AMOUNT][0].num == 20_000_000          # 2 million toman = 20M rial
    assert by[E.DATE][0].date == "2023-03-21"         # 1402/01/01 = Nowruz 2023
    assert by[E.PERSON][0].value == "حسن کریمی"


def test_entities_english():
    ents = E.extract_entities("Mr. John Smith paid 1,500,000 Rial on 03/08/2023, john@example.com")
    types = {e.type: e for e in ents}
    assert types[E.PERSON].value == "John Smith"
    assert types[E.AMOUNT].num == 1_500_000
    assert types[E.DATE].date == "2023-08-03"
    assert types[E.EMAIL].norm == "john@example.com"


def test_random_numbers_are_not_entities():
    ents = E.extract_entities("شماره سریال 1234567890 و کد 5555555555")
    assert not [e for e in ents if e.type in (E.NATIONAL_CODE, E.PHONE)]


# ---------------------------------------------------------------- pipeline
@pytest.fixture()
def env(tmp_path):
    files = make_all(tmp_path / "docs")
    db = Database(tmp_path / "index.db")
    s = Settings(roots=[str(tmp_path / "docs")], workers=2)
    yield tmp_path, files, db, s
    db.close()


def test_extract_each_type(env):
    _, files, _, _ = env
    assert "علی رضایی" in extract(str(files["docx"])).text
    assert "مریم احمدی" in extract(str(files["xlsx"])).text
    assert "John Smith" in extract(str(files["pptx"])).text
    assert "John Smith" in extract(str(files["pdf"])).text


def test_scan_search_categories_and_fileops(env):
    tmp, files, db, s = env
    pr = Scanner(db, s).run()
    assert pr.phase == "done" and pr.done == pr.found == len(files)

    # incremental: second scan skips everything
    pr2 = Scanner(db, s).run()
    assert pr2.done == 0 and pr2.skipped == len(files)

    # full text (Persian, with Arabic ي / ك variants normalized)
    r = search(db, Filter(text="قرارداد"))
    assert {"قرارداد.docx", "note.txt"} <= {x["name"] for x in r.rows}
    assert search(db, Filter(text="رضايي")).total >= 1   # Arabic yeh

    # entity filters
    assert search(db, Filter(national_code="0499370899")).total == 2   # docx + txt
    assert search(db, Filter(phone="*")).total >= 2
    big = search(db, Filter(amount_min=100_000_000))                  # >= 100M rial
    assert {x["name"] for x in big.rows} >= {"قرارداد.docx", "note.txt"}
    assert search(db, Filter(date_from="2023-08-01", date_to="2023-08-31")).total >= 3
    assert search(db, Filter(person="مریم")).total == 1
    assert search(db, Filter(kinds=["excel"])).total == 1
    assert search(db, Filter(filename="report")).total == 1
    # OR combination
    assert search(db, Filter(kinds=["excel"], filename="report", match_any=True)).total == 2

    # pagination
    r = search(db, Filter(), page=1, page_size=3)
    assert r.pages == -(-len(files) // 3) and len(r.rows) == 3

    # categories are saved filters
    cid = db.save_category("قراردادها", Filter(text="قرارداد", kinds=["word"]).to_dict(), "#3b82f6")
    cat = db.list_categories()[0]
    assert cat["id"] == cid
    assert search(db, Filter.from_dict(cat["filter"])).total == 1

    # export table
    rows = extract_table(db, all_ids(db, Filter()), [E.NATIONAL_CODE])
    assert rows and all(x["type"] == E.NATIONAL_CODE for x in rows)

    # copy, then undo
    ids = all_ids(db, Filter(kinds=["word", "excel"]))
    dest = tmp / "out"
    res = fileops.transfer(db, ids, str(dest), "copy")
    assert res.ok == 2 and len(list(dest.iterdir())) == 2
    fileops.undo(db, res.batch)
    assert list(dest.iterdir()) == []

    # move updates the index, undo puts it back
    xid = all_ids(db, Filter(kinds=["excel"]))
    res = fileops.transfer(db, xid, str(dest), "move")
    assert not files["xlsx"].exists() and db.get_file(xid[0])["folder"] == str(dest)
    fileops.undo(db, res.batch)
    assert files["xlsx"].exists() and db.get_file(xid[0])["path"] == str(files["xlsx"])

    # deleted files disappear on rescan
    files["txt"].unlink()
    pr3 = Scanner(db, s).run()
    assert pr3.removed == 1


def test_ocr_image(env):
    from app.core import ocr
    _, files, _, _ = env
    if not ocr.available() or "png" not in files:
        pytest.skip("tesseract or font not available")
    text = extract(str(files["png"])).text
    from app.core.textnorm import normalize
    assert "09121112233" in normalize(text).replace(" ", "")
