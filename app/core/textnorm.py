"""Persian/Arabic text normalization shared by indexing, search and entity extraction."""
from __future__ import annotations

import re

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_CHARS = str.maketrans({
    "ي": "ی", "ى": "ی", "ئ": "ی", "ك": "ک", "ة": "ه", "ۀ": "ه",
    "أ": "ا", "إ": "ا", "ٱ": "ا",
    "٬": ",", "،": ",", "٫": ".",
    "‌": " ", "‍": "", "‎": "", "‏": "", "﻿": "",
    "ـ": "",  # tatweel
})
_DIACRITICS = re.compile("[ً-ٰٟ]")
_SPACES = re.compile(r"[ \t ]+")


def fa_digits_to_en(s: str) -> str:
    return s.translate(_DIGITS)


def normalize(s: str) -> str:
    """Normalize text for indexing and matching (digits to ASCII, unify letters)."""
    if not s:
        return ""
    s = s.translate(_DIGITS).translate(_CHARS)
    s = _DIACRITICS.sub("", s)
    s = _SPACES.sub(" ", s)
    return s
