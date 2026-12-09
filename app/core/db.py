"""SQLite storage: files, full-text index (FTS5), entities, categories, file-operation log."""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

from app.config import data_dir
from app.core.entities import Entity
from app.core.textnorm import normalize

SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
    id          INTEGER PRIMARY KEY,
    path        TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    folder      TEXT NOT NULL,
    ext         TEXT NOT NULL,
    kind        TEXT NOT NULL,
    size        INTEGER NOT NULL,
    mtime       REAL NOT NULL,
    ctime       REAL,
    scanned_at  REAL,
    ocr_used    INTEGER DEFAULT 0,
    text_len    INTEGER DEFAULT 0,
    error       TEXT,
    deep        INTEGER DEFAULT 1   -- 1 = text was read (or there is none to read)
);
CREATE INDEX IF NOT EXISTS ix_files_kind  ON files(kind);
CREATE INDEX IF NOT EXISTS ix_files_mtime ON files(mtime);
CREATE INDEX IF NOT EXISTS ix_files_folder ON files(folder);

CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(
    name, body, tokenize = 'unicode61 remove_diacritics 2'
);

CREATE TABLE IF NOT EXISTS entities (
    id       INTEGER PRIMARY KEY,
    file_id  INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    type     TEXT NOT NULL,
    value    TEXT NOT NULL,
    norm     TEXT NOT NULL,
    num      REAL,
    date     TEXT
);
CREATE INDEX IF NOT EXISTS ix_ent_file ON entities(file_id);
CREATE INDEX IF NOT EXISTS ix_ent_norm ON entities(type, norm);
CREATE INDEX IF NOT EXISTS ix_ent_num  ON entities(type, num);
CREATE INDEX IF NOT EXISTS ix_ent_date ON entities(type, date);

CREATE TABLE IF NOT EXISTS categories (
    id      INTEGER PRIMARY KEY,
    name    TEXT NOT NULL UNIQUE,
    color   TEXT,
    filter  TEXT NOT NULL          -- JSON of search.Filter
);

CREATE TABLE IF NOT EXISTS operations (
    id       INTEGER PRIMARY KEY,
    batch    TEXT NOT NULL,
    ts       REAL NOT NULL,
    op       TEXT NOT NULL,        -- copy / move
    src      TEXT NOT NULL,
    dst      TEXT NOT NULL,
    undone   INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_ops_batch ON operations(batch);
"""


class Database:
    """Thread-safe wrapper. One connection guarded by a lock (SQLite + WAL)."""

    def __init__(self, path: str | Path | None = None):
        self.path = str(path or (data_dir() / "index.db"))
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.execute("PRAGMA cache_size=-32000")  # ~32 MB page cache
        self.conn.executescript(SCHEMA)
        cols = {r["name"] for r in self.conn.execute("PRAGMA table_info(files)")}
        if "deep" not in cols:  # index created by version 1.0
            self.conn.execute("ALTER TABLE files ADD COLUMN deep INTEGER DEFAULT 1")
        self.conn.commit()

    # -------------------------------------------------- low level helpers
    def execute(self, sql: str, params=()) -> sqlite3.Cursor:
        with self._lock:
            return self.conn.execute(sql, params)

    def query(self, sql: str, params=()) -> list[sqlite3.Row]:
        with self._lock:
            return self.conn.execute(sql, params).fetchall()

    def commit(self) -> None:
        with self._lock:
            self.conn.commit()

    def close(self) -> None:
        with self._lock:
            self.conn.close()

    # -------------------------------------------------- files
    def known_files(self, root: str) -> dict[str, tuple[float, int, int]]:
        """path -> (mtime, size, deep) for files already indexed under root."""
        prefix = str(Path(root))
        rows = self.query("SELECT path, mtime, size, deep FROM files WHERE path = ? OR path LIKE ? ESCAPE '\\'",
                          (prefix, _like_prefix(prefix)))
        return {r["path"]: (r["mtime"], r["size"], r["deep"]) for r in rows}

    def upsert_file(self, meta: dict, text: str, entities: list[Entity]) -> int:
        """Insert or replace one file with its text and entities (call commit() in batches)."""
        with self._lock:
            c = self.conn
            row = c.execute("SELECT id FROM files WHERE path = ?", (meta["path"],)).fetchone()
            cols = ("path", "name", "folder", "ext", "kind", "size", "mtime", "ctime",
                    "scanned_at", "ocr_used", "text_len", "error", "deep")
            vals = tuple(meta.get(k, 1 if k == "deep" else None) for k in cols)
            if row:
                fid = row["id"]
                c.execute(f"UPDATE files SET {', '.join(k + '=?' for k in cols)} WHERE id=?", vals + (fid,))
                c.execute("DELETE FROM fts WHERE rowid=?", (fid,))
                c.execute("DELETE FROM entities WHERE file_id=?", (fid,))
            else:
                cur = c.execute(f"INSERT INTO files ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", vals)
                fid = cur.lastrowid
            c.execute("INSERT INTO fts(rowid, name, body) VALUES (?, ?, ?)",
                      (fid, normalize(meta["name"]), normalize(text)))
            if entities:
                c.executemany("INSERT INTO entities(file_id, type, value, norm, num, date) VALUES (?,?,?,?,?,?)",
                              [(fid, e.type, e.value, e.norm, e.num, e.date) for e in entities])
            return fid

    def delete_paths(self, paths: list[str]) -> None:
        with self._lock:
            for p in paths:
                row = self.conn.execute("SELECT id FROM files WHERE path=?", (p,)).fetchone()
                if row:
                    self.conn.execute("DELETE FROM fts WHERE rowid=?", (row["id"],))
                    self.conn.execute("DELETE FROM files WHERE id=?", (row["id"],))

    def update_path(self, file_id: int, new_path: str) -> None:
        p = Path(new_path)
        with self._lock:
            self.conn.execute("UPDATE files SET path=?, name=?, folder=? WHERE id=?",
                              (str(p), p.name, str(p.parent), file_id))
            self.conn.execute("UPDATE fts SET name=? WHERE rowid=?", (normalize(p.name), file_id))

    def get_file(self, file_id: int) -> sqlite3.Row | None:
        rows = self.query("SELECT * FROM files WHERE id=?", (file_id,))
        return rows[0] if rows else None

    def get_text(self, file_id: int) -> str:
        rows = self.query("SELECT body FROM fts WHERE rowid=?", (file_id,))
        return rows[0]["body"] if rows else ""

    def get_entities(self, file_id: int) -> list[sqlite3.Row]:
        return self.query("SELECT type, value, norm, num, date FROM entities WHERE file_id=? ORDER BY type, id",
                          (file_id,))

    def stats(self) -> dict:
        r = self.query("SELECT COUNT(*) n, COALESCE(SUM(size),0) s, SUM(error IS NOT NULL) e FROM files")[0]
        kinds = {k["kind"]: k["n"] for k in self.query("SELECT kind, COUNT(*) n FROM files GROUP BY kind")}
        return {"files": r["n"], "bytes": r["s"], "errors": r["e"] or 0, "kinds": kinds}

    # -------------------------------------------------- categories
    def save_category(self, name: str, filter_dict: dict, color: str | None = None,
                      cat_id: int | None = None) -> int:
        data = json.dumps(filter_dict, ensure_ascii=False)
        with self._lock:
            if cat_id:
                self.conn.execute("UPDATE categories SET name=?, color=?, filter=? WHERE id=?",
                                  (name, color, data, cat_id))
                self.conn.commit()
                return cat_id
            cur = self.conn.execute("INSERT INTO categories(name, color, filter) VALUES (?,?,?)",
                                    (name, color, data))
            self.conn.commit()
            return cur.lastrowid

    def list_categories(self) -> list[dict]:
        return [{"id": r["id"], "name": r["name"], "color": r["color"], "filter": json.loads(r["filter"])}
                for r in self.query("SELECT * FROM categories ORDER BY name")]

    def delete_category(self, cat_id: int) -> None:
        self.execute("DELETE FROM categories WHERE id=?", (cat_id,))
        self.commit()


def _like_prefix(folder: str) -> str:
    esc = folder.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    sep = "\\\\" if "\\" in folder else "/"
    return esc.rstrip("\\/") + sep + "%"
