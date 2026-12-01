"""Entry point.

Part 1 (engine) ships a command-line interface for testing:
    python main.py scan  "D:\\Docs"
    python main.py search --text قرارداد --national-code "*" --page 1
    python main.py stats
The graphical interface (part 2) will launch when run with no arguments.
"""
from __future__ import annotations

import argparse
import sys

from app.config import Settings
from app.core.db import Database
from app.core.scanner import Scanner
from app.core.search import Filter, search


def _cli(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="smart-file-organizer")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sc = sub.add_parser("scan", help="index folders")
    sc.add_argument("folders", nargs="+")
    sc.add_argument("--force", action="store_true", help="re-read unchanged files")
    sc.add_argument("--no-ocr", action="store_true")

    se = sub.add_parser("search", help="search the index")
    se.add_argument("--text", default="")
    se.add_argument("--filename", default="")
    se.add_argument("--kind", action="append", default=[])
    se.add_argument("--national-code", default="")
    se.add_argument("--phone", default="")
    se.add_argument("--person", default="")
    se.add_argument("--amount-min", type=float)
    se.add_argument("--amount-max", type=float)
    se.add_argument("--date-from", default="")
    se.add_argument("--date-to", default="")
    se.add_argument("--any", action="store_true", help="match any condition instead of all")
    se.add_argument("--page", type=int, default=1)

    sub.add_parser("stats", help="index statistics")
    a = ap.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    db = Database()
    s = Settings.load()

    if a.cmd == "scan":
        if a.no_ocr:
            s.ocr_enabled = False

        def show(p):
            print(f"\r{p.phase:9} found={p.found} todo={p.todo} done={p.done} "
                  f"skipped={p.skipped} errors={p.errors}", end="", flush=True)
        Scanner(db, s, show).run(a.folders, force=a.force)
        print()
    elif a.cmd == "search":
        flt = Filter(text=a.text, filename=a.filename, kinds=a.kind, national_code=a.national_code,
                     phone=a.phone, person=a.person, amount_min=a.amount_min, amount_max=a.amount_max,
                     date_from=a.date_from, date_to=a.date_to, match_any=a.any)
        r = search(db, flt, page=a.page)
        print(f"{r.total} results — page {r.page}/{r.pages}")
        for row in r.rows:
            print(f"[{row['kind']:10}] {row['path']}\n             {row['snippet'][:140]}")
    elif a.cmd == "stats":
        print(db.stats())
    return 0


def _windowed_logging() -> None:
    """A windowed .exe has no console: send stdout/stderr to a log file instead."""
    if sys.stdout is None or sys.stderr is None:
        from app.config import data_dir
        log = open(data_dir() / "app.log", "a", encoding="utf-8", buffering=1)  # noqa: SIM115
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


def main() -> int:
    _windowed_logging()
    if len(sys.argv) > 1:
        return _cli(sys.argv[1:])
    try:
        from app.ui.main_window import run  # part 2
    except ImportError:
        print(__doc__)
        return 0
    return run()


if __name__ == "__main__":
    sys.exit(main())
