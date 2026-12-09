"""Copy / move selected files into a folder, with a log so a batch can be undone."""
from __future__ import annotations

import shutil
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from app.core.db import Database


@dataclass
class OpResult:
    batch: str
    ok: int = 0
    failed: list[tuple[str, str]] = field(default_factory=list)  # (path, error)


def _free_name(target: Path) -> Path:
    if not target.exists():
        return target
    stem, suf, i = target.stem, target.suffix, 1
    while True:
        cand = target.with_name(f"{stem} ({i}){suf}")
        if not cand.exists():
            return cand
        i += 1


def transfer(db: Database, file_ids: list[int], dest_folder: str, mode: str = "copy",
             keep_structure_from: str | None = None,
             by_kind: bool | dict[str, str] = False,
             on_progress: Callable[[int, int], None] | None = None) -> OpResult:
    """mode: 'copy' or 'move'. keep_structure_from: recreate sub-folders relative to this folder.

    by_kind: put every file type in its own sub-folder (a dict maps kind -> folder name).
    """
    assert mode in ("copy", "move")
    dest = Path(dest_folder)
    dest.mkdir(parents=True, exist_ok=True)
    res = OpResult(batch=uuid.uuid4().hex[:12])
    for i, fid in enumerate(file_ids, 1):
        row = db.get_file(fid)
        if row is None:
            continue
        src = Path(row["path"])
        try:
            sub = dest
            if by_kind:
                names = by_kind if isinstance(by_kind, dict) else {}
                sub = dest / names.get(row["kind"], row["kind"].capitalize())
            if keep_structure_from:
                try:
                    sub = sub / src.parent.relative_to(keep_structure_from)
                except ValueError:
                    pass
            sub.mkdir(parents=True, exist_ok=True)
            target = _free_name(sub / src.name)
            if mode == "copy":
                shutil.copy2(src, target)
            else:
                shutil.move(str(src), str(target))
                db.update_path(fid, str(target))
            db.execute("INSERT INTO operations(batch, ts, op, src, dst) VALUES (?,?,?,?,?)",
                       (res.batch, time.time(), mode, str(src), str(target)))
            res.ok += 1
        except Exception as e:  # noqa: BLE001
            res.failed.append((str(src), str(e)))
        if on_progress:
            on_progress(i, len(file_ids))
    db.commit()
    return res


def batches(db: Database, limit: int = 50) -> list[dict]:
    rows = db.query("SELECT batch, op, MIN(ts) ts, COUNT(*) n, MAX(undone) undone FROM operations "
                    "GROUP BY batch ORDER BY ts DESC LIMIT ?", (limit,))
    return [dict(r) for r in rows]


def undo(db: Database, batch: str) -> OpResult:
    """Copies are deleted; moved files go back to where they were."""
    res = OpResult(batch=batch)
    rows = db.query("SELECT * FROM operations WHERE batch=? AND undone=0 ORDER BY id DESC", (batch,))
    for r in rows:
        src, dst = Path(r["src"]), Path(r["dst"])
        try:
            if r["op"] == "copy":
                if dst.exists():
                    dst.unlink()
            else:
                src.parent.mkdir(parents=True, exist_ok=True)
                back = _free_name(src)
                shutil.move(str(dst), str(back))
                f = db.query("SELECT id FROM files WHERE path=?", (str(dst),))
                if f:
                    db.update_path(f[0]["id"], str(back))
            db.execute("UPDATE operations SET undone=1 WHERE id=?", (r["id"],))
            res.ok += 1
        except Exception as e:  # noqa: BLE001
            res.failed.append((str(dst), str(e)))
    db.commit()
    return res
