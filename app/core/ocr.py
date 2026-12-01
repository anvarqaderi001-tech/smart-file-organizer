"""Offline OCR via Tesseract (Persian + English)."""
from __future__ import annotations

import os
import threading

from PIL import Image, ImageOps

from app.config import find_tessdata, find_tesseract

_lock = threading.Lock()
_ready: bool | None = None


def _setup() -> bool:
    global _ready
    with _lock:
        if _ready is not None:
            return _ready
        try:
            import pytesseract
            cmd = find_tesseract()
            if not cmd:
                _ready = False
                return False
            pytesseract.pytesseract.tesseract_cmd = cmd
            td = find_tessdata()
            if td:
                os.environ["TESSDATA_PREFIX"] = td
            pytesseract.get_tesseract_version()
            _ready = True
        except Exception:
            _ready = False
        return _ready


def available() -> bool:
    return _setup()


def available_languages(wanted: str) -> str:
    """Keep only installed languages from e.g. 'fas+eng'."""
    import pytesseract
    try:
        have = set(pytesseract.get_languages(config=""))
    except Exception:
        return wanted
    langs = [l for l in wanted.split("+") if l in have]
    return "+".join(langs) or "eng"


def _prepare(img: Image.Image) -> Image.Image:
    img = ImageOps.exif_transpose(img)
    if img.mode not in ("L", "RGB"):
        img = img.convert("RGB")
    img = img.convert("L")
    w, h = img.size
    longest = max(w, h)
    if longest < 1200:  # small scans: upscale for better accuracy
        f = 1200 / longest
        img = img.resize((int(w * f), int(h * f)), Image.LANCZOS)
    elif longest > 4000:  # huge photos: downscale to save RAM/time
        f = 4000 / longest
        img = img.resize((int(w * f), int(h * f)), Image.LANCZOS)
    return img


def ocr_image(img: Image.Image, langs: str = "fas+eng") -> str:
    if not _setup():
        raise RuntimeError("Tesseract OCR not found")
    import pytesseract
    return pytesseract.image_to_string(_prepare(img), lang=available_languages(langs),
                                       config="--psm 3", timeout=180)


def ocr_file(path: str, langs: str = "fas+eng", max_frames: int = 20) -> str:
    parts = []
    with Image.open(path) as im:
        n = getattr(im, "n_frames", 1)
        for i in range(min(n, max_frames)):
            if n > 1:
                im.seek(i)
            parts.append(ocr_image(im.copy(), langs))
    return "\n".join(parts)
