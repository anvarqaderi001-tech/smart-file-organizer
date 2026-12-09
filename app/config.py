"""Application paths and settings."""
from __future__ import annotations

import json
import os
import shutil
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

APP_NAME = "SmartFileOrganizer"
APP_TITLE_FA = "سازمان‌دهندهٔ هوشمند فایل"
APP_TITLE_EN = "Smart File Organizer"
APP_TITLE_KU = "ڕێکخەری زیرەکی فایل"
APP_VERSION = "1.1.0"


def app_root() -> Path:
    """Folder that holds the program (works for source and PyInstaller builds)."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


def assets_dir() -> Path:
    return app_root() / "app" / "assets"


def font_path(weight: str = "Regular") -> Path:
    return assets_dir() / "fonts" / f"Vazirmatn-{weight}.ttf"


def data_dir() -> Path:
    """Per-user folder for the database, settings and logs."""
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME")
    if base:
        d = Path(base) / APP_NAME
    else:
        d = Path.home() / f".{APP_NAME.lower()}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def find_tesseract() -> str | None:
    """Locate tesseract: bundled copy first, then common installs, then PATH."""
    candidates = [
        app_root() / "tesseract" / "tesseract.exe",
        Path(sys.executable).parent / "tesseract" / "tesseract.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tesseract-OCR" / "tesseract.exe",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Tesseract-OCR" / "tesseract.exe",
    ]
    env = os.environ.get("TESSERACT_CMD")
    if env:
        candidates.insert(0, Path(env))
    for c in candidates:
        if c.is_file():
            return str(c)
    return shutil.which("tesseract")


def find_tessdata() -> str | None:
    """Bundled tessdata folder (fas + eng) if present."""
    env = os.environ.get("TESSDATA_PREFIX")
    for c in [
        Path(env) if env else None,
        Path(sys.executable).parent / "tesseract" / "tessdata",
        app_root() / "tesseract" / "tessdata",
        app_root() / "tessdata",
    ]:
        if c and (c / "fas.traineddata").is_file():
            return str(c)
    return None


# Folders that are never worth indexing.
DEFAULT_EXCLUDES = [
    "Windows", "Program Files", "Program Files (x86)", "ProgramData",
    "$Recycle.Bin", "System Volume Information", "AppData",
    "node_modules", ".git", "__pycache__", ".venv", "venv",
]


@dataclass
class Settings:
    roots: list[str] = field(default_factory=list)
    excludes: list[str] = field(default_factory=lambda: list(DEFAULT_EXCLUDES))
    ocr_enabled: bool = True
    ocr_languages: str = "fas+eng"
    max_file_mb: int = 200            # skip bigger files
    max_pdf_ocr_pages: int = 40       # OCR at most this many scanned pages per PDF
    max_text_chars: int = 2_000_000   # cap stored text per file
    workers: int = max(1, min(4, (os.cpu_count() or 2) - 1))  # tuned for 8 GB RAM
    language: str = "fa"              # UI language: fa / en / ckb (Sorani Kurdish)
    welcome_done: bool = False        # the first-run language screen has been shown
    theme: str = "auto"               # auto / light / dark
    person_names: list[str] = field(default_factory=list)  # user-supplied names to detect

    @classmethod
    def load(cls) -> "Settings":
        p = data_dir() / "settings.json"
        if p.is_file():
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
                known = {k: v for k, v in raw.items() if k in cls.__dataclass_fields__}
                return cls(**known)
            except Exception:
                pass
        return cls()

    def save(self) -> None:
        p = data_dir() / "settings.json"
        p.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")
