"""Search with combinable filters and pagination. A category is just a saved Filter."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime

from app.core import entities as E
from app.core.db import Database
from app.core.textnorm import normalize

PAGE_SIZE = 20


@dataclass
class Filter:
    text: str = ""                        # words in content or name
    filename: str = ""                    # substring of file name
    kinds: list[str] = field(default_factory=list)  # word/excel/pdf/image/powerpoint/text/other
    folder: str = ""                      # only files under this folder
    folders: list[str] = field(default_factory=list)  # only files under any of these folders
    text_column: str = ""                 # "" = name and content, "body" = content only
    modified_from: str = ""               # YYYY-MM-DD (file modified date)
    modified_to: str = ""
    size_min_kb: int | None = None
    size_max_kb: int | None = None
    # entity filters: "" = not used, "*" = file must contain any, otherwise a value to match
    national_code: str = ""
    phone: str = ""
    person: str = ""
    email: str = ""
    has_amount: bool = False
    amount_min: float | None = None       # in Rial
    amount_max: float | None = None
    has_date: bool = False
    date_from: str = ""                   # dates written inside the text (ISO, Gregorian)
    date_to: str = ""
    match_any: bool = False               # False = all conditions (AND); True = any (OR)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Filter":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})

    def is_empty(self) -> bool:
        return self == Filter(match_any=self.match_any)


@dataclass
class SearchResult:
    total: int
    page: int
    pages: int
    rows: list[dict]


def _fts_query(text: str, column: str = "") -> str:
    """Turn user text into a safe FTS5 query: every word must appear (prefix match)."""
    terms = re.findall(r"\w+", normalize(text))
    q = " AND ".join(f'"{t}"*' for t in terms)
    return f"{column} : ({q})" if q and column in ("name", "body") else q


def _under(folder: str) -> tuple[str, list]:
    """Condition for 'inside this folder' (the separator keeps D:\\Docs from matching D:\\Docs2)."""
    base = folder.rstrip("\\/")
    esc = base.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    sep = "\\\\" if "\\" in folder else "/"
    return "(f.path = ? OR f.path LIKE ? ESCAPE '\\')", [base, esc + sep + "%"]


def _ts(day: str, end: bool = False) -> float:
    d = datetime.strptime(day, "%Y-%m-%d")
    return d.timestamp() + (86399 if end else 0)


def _entity_exists(etype: str, extra: str = "", params: list | None = None) -> tuple[str, list]:
    return (f"EXISTS (SELECT 1 FROM entities e WHERE e.file_id = f.id AND e.type = ?{extra})",
            [etype] + (params or []))


def build_where(flt: Filter) -> tuple[str, list]:
    conds: list[tuple[str, list]] = []

    if flt.text.strip():
        q = _fts_query(flt.text, flt.text_column)
        if q:
            conds.append(("f.id IN (SELECT rowid FROM fts WHERE fts MATCH ?)", [q]))
    if flt.filename.strip():
        conds.append(("f.name LIKE ?", [f"%{flt.filename.strip()}%"]))
    if flt.kinds:
        conds.append((f"f.kind IN ({','.join('?' * len(flt.kinds))})", list(flt.kinds)))
    if flt.folder.strip():
        conds.append(_under(flt.folder.strip()))
    if flt.folders:
        parts = [_under(f) for f in flt.folders]
        conds.append((" OR ".join(c for c, _ in parts), [p for _, ps in parts for p in ps]))
    if flt.modified_from:
        conds.append(("f.mtime >= ?", [_ts(flt.modified_from)]))
    if flt.modified_to:
        conds.append(("f.mtime <= ?", [_ts(flt.modified_to, end=True)]))
    if flt.size_min_kb is not None:
        conds.append(("f.size >= ?", [flt.size_min_kb * 1024]))
    if flt.size_max_kb is not None:
        conds.append(("f.size <= ?", [flt.size_max_kb * 1024]))

    for etype, val in ((E.NATIONAL_CODE, flt.national_code), (E.PHONE, flt.phone)):
        val = normalize(val).strip()
        if val == "*":
            conds.append(_entity_exists(etype))
        elif val:
            digits = re.sub(r"\D", "", val)
            conds.append(_entity_exists(etype, " AND e.norm LIKE ?", [f"%{digits}%"]))
    for etype, val in ((E.PERSON, flt.person), (E.EMAIL, flt.email)):
        val = normalize(val).strip()
        if val == "*":
            conds.append(_entity_exists(etype))
        elif val:
            conds.append(_entity_exists(etype, " AND e.norm LIKE ?", [f"%{val.lower()}%"]))

    if flt.has_amount or flt.amount_min is not None or flt.amount_max is not None:
        extra, p = "", []
        if flt.amount_min is not None:
            extra += " AND e.num >= ?"
            p.append(flt.amount_min)
        if flt.amount_max is not None:
            extra += " AND e.num <= ?"
            p.append(flt.amount_max)
        conds.append(_entity_exists(E.AMOUNT, extra, p))

    if flt.has_date or flt.date_from or flt.date_to:
        extra, p = "", []
        if flt.date_from:
            extra += " AND e.date >= ?"
            p.append(flt.date_from)
        if flt.date_to:
            extra += " AND e.date <= ?"
            p.append(flt.date_to)
        conds.append(_entity_exists(E.DATE, extra, p))

    if not conds:
        return "1=1", []
    joiner = " OR " if flt.match_any else " AND "
    return joiner.join(f"({c})" for c, _ in conds), [p for _, ps in conds for p in ps]


SORTS = {
    "name": "f.name COLLATE NOCASE",
    "mtime": "f.mtime DESC",
    "size": "f.size DESC",
    "kind": "f.kind, f.name COLLATE NOCASE",
    "path": "f.path COLLATE NOCASE",
}


def search(db: Database, flt: Filter, page: int = 1, page_size: int = PAGE_SIZE,
           sort: str = "mtime") -> SearchResult:
    where, params = build_where(flt)
    total = db.query(f"SELECT COUNT(*) n FROM files f WHERE {where}", params)[0]["n"]
    pages = max(1, -(-total // page_size))
    page = min(max(1, page), pages)
    rows = db.query(
        f"SELECT f.* FROM files f WHERE {where} ORDER BY {SORTS.get(sort, SORTS['mtime'])} LIMIT ? OFFSET ?",
        params + [page_size, (page - 1) * page_size])
    out = [dict(r) for r in rows]
    _attach_snippets(db, out, flt)
    return SearchResult(total=total, page=page, pages=pages, rows=out)


def all_ids(db: Database, flt: Filter) -> list[int]:
    """Every matching file id (for 'select all results' / export / bulk copy)."""
    where, params = build_where(flt)
    return [r["id"] for r in db.query(f"SELECT f.id FROM files f WHERE {where}", params)]


def _attach_snippets(db: Database, rows: list[dict], flt: Filter) -> None:
    if not rows:
        return
    ids = [r["id"] for r in rows]
    q = _fts_query(flt.text, flt.text_column) if flt.text.strip() else ""
    snips: dict[int, str] = {}
    if q:
        for r in db.query(
                f"SELECT rowid, snippet(fts, 1, '[', ']', ' … ', 24) s FROM fts "
                f"WHERE fts MATCH ? AND rowid IN ({','.join('?' * len(ids))})", [q] + ids):
            snips[r["rowid"]] = r["s"]
    missing = [i for i in ids if i not in snips]
    if missing:
        for r in db.query(f"SELECT rowid, substr(body, 1, 200) s FROM fts WHERE rowid IN "
                          f"({','.join('?' * len(missing))})", missing):
            snips[r["rowid"]] = " ".join((r["s"] or "").split())
    for r in rows:
        r["snippet"] = snips.get(r["id"], "")


def extract_table(db: Database, file_ids: list[int], types: list[str] | None = None) -> list[dict]:
    """Flat table of extracted entities for the given files (used for export)."""
    if not file_ids:
        return []
    types = types or E.ENTITY_TYPES
    out = []
    for chunk in (file_ids[i:i + 500] for i in range(0, len(file_ids), 500)):
        rows = db.query(
            f"SELECT f.id, f.name, f.path, e.type, e.value, e.norm, e.num, e.date FROM entities e "
            f"JOIN files f ON f.id = e.file_id WHERE f.id IN ({','.join('?' * len(chunk))}) "
            f"AND e.type IN ({','.join('?' * len(types))}) ORDER BY f.name, e.type",
            chunk + types)
        out.extend(dict(r) for r in rows)
    return out
