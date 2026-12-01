"""Extract structured data from text: national code, phone, amount, date, name, email.

Every entity is returned as Entity(type, value, norm, num, date):
  value -> as written in the document (for display)
  norm  -> normalized string used for exact matching
  num   -> numeric value (amounts, in Rial) for range filters
  date  -> ISO Gregorian date (YYYY-MM-DD) for range filters
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from app.core.textnorm import normalize

NATIONAL_CODE = "national_code"
PHONE = "phone"
AMOUNT = "amount"
DATE = "date"
PERSON = "person"
EMAIL = "email"
ENTITY_TYPES = [NATIONAL_CODE, PHONE, AMOUNT, DATE, PERSON, EMAIL]

MAX_PER_TYPE = 500  # keep huge spreadsheets from flooding the database


@dataclass(frozen=True)
class Entity:
    type: str
    value: str
    norm: str
    num: float | None = None
    date: str | None = None


# ------------------------------------------------------------- national code
def valid_national_code(code: str) -> bool:
    if not re.fullmatch(r"\d{10}", code) or len(set(code)) == 1:
        return False
    check = int(code[9])
    s = sum(int(code[i]) * (10 - i) for i in range(9)) % 11
    return check == (s if s < 2 else 11 - s)


_NC = re.compile(r"(?<![\d])(\d{3}[-\s]?\d{6}[-\s]?\d)(?![\d])")


def _national_codes(t: str):
    for m in _NC.finditer(t):
        code = re.sub(r"\D", "", m.group(1))
        if valid_national_code(code):
            yield Entity(NATIONAL_CODE, m.group(1), code)


# ------------------------------------------------------------- phone
_MOBILE = re.compile(r"(?<![\d+])(?:\+98|0098|98|0)?[\s-]?(9\d{2})[\s-]?(\d{3})[\s-]?(\d{4})(?!\d)")
_LANDLINE = re.compile(r"(?<![\d])(0\d{2})[\s-]?(\d{8})(?!\d)")


def _phones(t: str):
    seen = set()
    for m in _MOBILE.finditer(t):
        raw = m.group(0).strip()
        # require a prefix (0 / +98 / 98) so random 10-digit numbers are not phones
        if not re.match(r"^(\+98|0098|98|0)", raw):
            continue
        norm = "0" + "".join(m.groups())
        if norm not in seen:
            seen.add(norm)
            yield Entity(PHONE, raw, norm)
    for m in _LANDLINE.finditer(t):
        norm = m.group(1) + m.group(2)
        if norm.startswith("09") or norm in seen:
            continue
        seen.add(norm)
        yield Entity(PHONE, m.group(0), norm)


# ------------------------------------------------------------- amount
_NUM = r"\d{1,3}(?:[,\s]\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_SCALE = {"هزار": 1e3, "میلیون": 1e6, "میلیارد": 1e9, "thousand": 1e3, "million": 1e6, "billion": 1e9}
_UNIT = {"ریال": 1, "rial": 1, "rials": 1, "irr": 1, "تومان": 10, "toman": 10, "tomans": 10}
_AMOUNT_AFTER = re.compile(
    rf"({_NUM})\s*(هزار|میلیون|میلیارد|thousand|million|billion)?\s*(ریال|تومان|rials?|tomans?|IRR)\b",
    re.IGNORECASE)
_AMOUNT_BEFORE = re.compile(rf"(?:مبلغ|به\s*مبلغ|amount)\s*[:：]?\s*({_NUM})\s*(هزار|میلیون|میلیارد)?",
                            re.IGNORECASE)


def _to_float(s: str) -> float | None:
    try:
        return float(re.sub(r"[,\s]", "", s))
    except ValueError:
        return None


def _amounts(t: str):
    spans = []
    for m in _AMOUNT_AFTER.finditer(t):
        n = _to_float(m.group(1))
        if n is None:
            continue
        n *= _SCALE.get((m.group(2) or "").lower(), 1) * _UNIT.get(m.group(3).lower(), 1)
        spans.append(m.span())
        yield Entity(AMOUNT, m.group(0).strip(), str(int(n)), num=n)
    for m in _AMOUNT_BEFORE.finditer(t):
        if any(a <= m.start(1) < b for a, b in spans):
            continue
        n = _to_float(m.group(1))
        if n is None or n < 1000:  # bare "مبلغ 5" is noise
            continue
        n *= _SCALE.get(m.group(2) or "", 1)
        yield Entity(AMOUNT, m.group(0).strip(), str(int(n)), num=n)


# ------------------------------------------------------------- date
_YMD = re.compile(r"(?<!\d)(1[34]\d{2}|19\d{2}|20\d{2})[/\-.](\d{1,2})[/\-.](\d{1,2})(?!\d)")
_DMY = re.compile(r"(?<!\d)(\d{1,2})[/\-.](\d{1,2})[/\-.](1[34]\d{2}|19\d{2}|20\d{2})(?!\d)")


def _to_iso(y: int, m: int, d: int) -> str | None:
    if not (1 <= m <= 12 and 1 <= d <= 31):
        return None
    try:
        if 1300 <= y <= 1499:  # Jalali (Shamsi)
            import jdatetime
            return jdatetime.date(y, m, d).togregorian().isoformat()
        return date(y, m, d).isoformat()
    except (ValueError, ImportError):
        return None


def _dates(t: str):
    for m in _YMD.finditer(t):
        y, mo, d = map(int, m.groups())
        iso = _to_iso(y, mo, d)
        if iso:
            yield Entity(DATE, m.group(0), f"{y:04d}/{mo:02d}/{d:02d}", date=iso)
    for m in _DMY.finditer(t):
        d, mo, y = map(int, m.groups())
        iso = _to_iso(y, mo, d)
        if iso:
            yield Entity(DATE, m.group(0), f"{y:04d}/{mo:02d}/{d:02d}", date=iso)


# ------------------------------------------------------------- person
_FA_TITLE = r"(?:آقای|اقای|خانم|جناب|سرکار|دکتر|مهندس|استاد|حاج|حاجیه)"
_FA_WORD = r"[؀-ۿ]{2,}"
_FA_STOP = {"و", "به", "از", "با", "در", "که", "را", "این", "آن", "برای", "تا", "محترم", "عزیز",
            "گرامی", "مدیر", "مدیرعامل", "رئیس", "ریاست", "فرزند", "شماره", "کد", "ملی", "تلفن"}
_FA_PERSON = re.compile(rf"{_FA_TITLE}\s+(?:{_FA_TITLE}\s+)?((?:{_FA_WORD})(?:\s+{_FA_WORD}){{0,2}})")
_EN_PERSON = re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Dr|Prof|Eng)\.?\s+((?:[A-Z][a-z]+)(?:\s+[A-Z][a-z]+){0,2})")


def _persons(t: str, known: list[str] | None):
    for m in _FA_PERSON.finditer(t):
        words = []
        for w in m.group(1).split():
            if w in _FA_STOP:
                break
            words.append(w)
        if words:
            name = " ".join(words)
            yield Entity(PERSON, name, name)
    for m in _EN_PERSON.finditer(t):
        yield Entity(PERSON, m.group(1), m.group(1).lower())
    for name in known or []:
        n = normalize(name).strip()
        if n and n in t:
            yield Entity(PERSON, name, n if not n.isascii() else n.lower())


# ------------------------------------------------------------- email
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def _emails(t: str):
    for m in _EMAIL.finditer(t):
        yield Entity(EMAIL, m.group(0), m.group(0).lower())


# ------------------------------------------------------------- public API
def extract_entities(text: str, known_names: list[str] | None = None) -> list[Entity]:
    t = normalize(text)
    out: list[Entity] = []
    for gen in (_national_codes(t), _phones(t), _amounts(t), _dates(t),
                _persons(t, known_names), _emails(t)):
        seen, count = set(), 0
        for e in gen:
            if e.norm in seen:
                continue
            seen.add(e.norm)
            out.append(e)
            count += 1
            if count >= MAX_PER_TYPE:
                break
    # a national code is also a 10-digit number; don't double-report it as a phone
    ncs = {e.norm for e in out if e.type == NATIONAL_CODE}
    return [e for e in out if not (e.type == PHONE and e.norm.lstrip("0") in ncs)]
