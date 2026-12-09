"""Folder scanner: walks folders, extracts text in worker threads, writes to the database.

Incremental: unchanged files (same mtime + size) are skipped; files that disappeared are removed.
Supports pause / resume / cancel and reports progress through a callback.
"""
from __future__ import annotations

import os
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from app.config import Settings
from app.core.db import Database
from app.core.entities import extract_entities
from app.core.extractors import EXT_KIND, TEXT_KINDS, ExtractOptions, extract, kind_of


@dataclass
class ScanProgress:
    phase: str = "listing"     # listing / indexing / done / cancelled
    found: int = 0             # files discovered
    todo: int = 0              # files that need (re)indexing
    done: int = 0
    skipped: int = 0           # unchanged files
    errors: int = 0
    removed: int = 0
    current: str = ""
    started: float = field(default_factory=time.time)


class Scanner:
    def __init__(self, db: Database, settings: Settings,
                 on_progress: Callable[[ScanProgress], None] | None = None,
                 index_all_types: bool = True):
        self.db = db
        self.s = settings
        self.on_progress = on_progress or (lambda p: None)
        self.index_all_types = index_all_types   # also index name/size of unknown file types
        self._cancel = threading.Event()
        self._run = threading.Event()
        self._run.set()
        self.progress = ScanProgress()

    # ---------------------------------------------- control (call from any thread)
    def pause(self):
        self._run.clear()

    def resume(self):
        self._run.set()

    def cancel(self):
        self._cancel.set()
        self._run.set()

    @property
    def paused(self) -> bool:
        return not self._run.is_set()

    # ---------------------------------------------- listing
    def _excluded(self, name: str) -> bool:
        low = name.lower()
        return low.startswith(("~$", ".")) or any(low == e.lower() for e in self.s.excludes)

    def _walk(self, root: str):
        stack = [root]
        while stack and not self._cancel.is_set():
            d = stack.pop()
            try:
                with os.scandir(d) as it:
                    for e in it:
                        if self._excluded(e.name):
                            continue
                        try:
                            if e.is_dir(follow_symlinks=False):
                                stack.append(e.path)
                            elif e.is_file(follow_symlinks=False):
                                if not self.index_all_types and Path(e.name).suffix.lower() not in EXT_KIND:
                                    continue
                                st = e.stat()
                                yield e.path, st
                        except OSError:
                            continue
            except OSError:  # permission denied etc.
                continue

    # ---------------------------------------------- work
    def _process(self, path: str, st: os.stat_result, deep: bool = True) -> tuple[dict, str, list]:
        self._run.wait()
        p = Path(path)
        kind = kind_of(path)
        meta = {"path": str(p), "name": p.name, "folder": str(p.parent), "ext": p.suffix.lower(),
                "kind": kind, "size": st.st_size, "mtime": st.st_mtime,
                "ctime": getattr(st, "st_birthtime", st.st_ctime), "scanned_at": time.time(),
                "ocr_used": 0, "text_len": 0, "error": None,
                "deep": int(deep or kind not in TEXT_KINDS)}
        text, ents = "", []
        if kind in TEXT_KINDS and deep:
            if st.st_size > self.s.max_file_mb * 1024 * 1024:
                meta["error"] = f"skipped: larger than {self.s.max_file_mb} MB"
            else:
                opt = ExtractOptions(self.s.ocr_enabled, self.s.ocr_languages,
                                     self.s.max_pdf_ocr_pages, self.s.max_text_chars)
                res = extract(path, opt)
                text = res.text or ""
                meta["ocr_used"] = int(res.ocr_used)
                meta["error"] = res.error
                meta["text_len"] = len(text)
                if text:
                    ents = extract_entities(text, self.s.person_names)
        return meta, text, ents

    def run(self, roots: list[str] | None = None, force: bool = False, deep: bool = True,
            only_kinds: list[str] | set[str] | None = None) -> ScanProgress:
        """Blocking scan. Run it in a background thread from the UI.

        deep=False is a fast scan: only names and file details are stored, no text is read.
        An already-indexed file is re-read when a deep scan finds it was only scanned fast.
        only_kinds limits the work to those file kinds; other files are left as they are.
        """
        only = set(only_kinds) if only_kinds else None
        roots = [str(Path(r)) for r in (roots or self.s.roots)]
        pr = self.progress = ScanProgress()
        todo: list[tuple[str, os.stat_result]] = []
        seen: set[str] = set()
        last_emit = 0.0

        for root in roots:
            known = self.db.known_files(root)
            for path, st in self._walk(root):
                seen.add(path)   # also when ignored below, so it is not treated as deleted
                if only is not None and kind_of(path) not in only:
                    continue
                pr.found += 1
                old = known.get(path)
                if not force and old and abs(old[0] - st.st_mtime) < 1 and old[1] == st.st_size \
                        and (old[2] or not deep):
                    pr.skipped += 1
                else:
                    todo.append((path, st))
                if time.time() - last_emit > 0.3:
                    pr.todo = len(todo)
                    pr.current = path
                    self.on_progress(pr)
                    last_emit = time.time()
            if self._cancel.is_set():
                break
            gone = [p for p in known if p not in seen]
            if gone and not self._cancel.is_set():
                self.db.delete_paths(gone)
                self.db.commit()
                pr.removed += len(gone)

        pr.todo = len(todo)
        pr.phase = "indexing"
        self.on_progress(pr)

        pending_commit = 0
        workers = max(1, self.s.workers)
        it = iter(todo)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {}

            def submit_next():
                try:
                    path, st = next(it)
                except StopIteration:
                    return False
                futures[pool.submit(self._process, path, st, deep)] = path
                return True

            for _ in range(workers * 2):  # bounded queue keeps memory low
                if not submit_next():
                    break
            while futures:
                done, _ = wait(futures, timeout=0.5, return_when=FIRST_COMPLETED)
                for f in done:
                    path = futures.pop(f)
                    try:
                        meta, text, ents = f.result()
                        self.db.upsert_file(meta, text, ents)
                        if meta["error"]:
                            pr.errors += 1
                    except Exception:  # noqa: BLE001
                        pr.errors += 1
                    pr.done += 1
                    pr.current = path
                    pending_commit += 1
                    if pending_commit >= 25:
                        self.db.commit()
                        pending_commit = 0
                    if not self._cancel.is_set():
                        submit_next()
                if time.time() - last_emit > 0.3:
                    self.on_progress(pr)
                    last_emit = time.time()
        self.db.commit()
        pr.phase = "cancelled" if self._cancel.is_set() else "done"
        pr.current = ""
        self.on_progress(pr)
        return pr
