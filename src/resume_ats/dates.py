"""Date patterns, interpretation and month arithmetic (spec §4.9)."""
from __future__ import annotations

import re
from datetime import date

from .models import YM, DateRange

MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
         r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
DATE = (r"(?:\b" + MONTH + r"\.?,?\s*'?(?:(?:19|20)\d{2}|\d{2})\b)"
        r"|(?:\b(?:0?[1-9]|1[0-2])[/.-](?:19|20)\d{2}\b)"
        r"|(?:\b(?:19|20)\d{2}[/.-](?:0[1-9]|1[0-2])\b)"
        r"|(?:\b(?:spring|summer|fall|autumn|winter)\s(?:19|20)\d{2}\b)"
        r"|(?:\b(?:19|20)\d{2}\b)")
OPEN = r"(?:present|current|currently|now|ongoing|till\s+date|to\s+date|till\s+now|today)"
SEP = r"\s*(?:-|–|—|\bto\b|\buntil\b|\btill\b|\bthrough\b)\s*"
RANGE = r"(?P<start>" + DATE + r")(?P<sep>" + SEP + r")(?P<end>" + DATE + r"|" + OPEN + r")"

RX_RANGE = re.compile(RANGE, re.I)
RX_DATE = re.compile(DATE, re.I)
RX_OPEN = re.compile(r"^" + OPEN + r"$", re.I)
RX_DATE_ONLY = re.compile(r"^\W*(?:" + RANGE + r"|" + DATE + r")\W*$", re.I)

_MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
_SEASON = {"spring": 3, "summer": 6, "fall": 9, "autumn": 9, "winter": 12}
REJECTED_CLASSES = {"m_yyyy", "mm_yyyy_alt", "yyyy_mm", "mon_dot_yyyy", "apostrophe_year", "season"}


def parse_date(raw: str, as_of: date) -> YM | None:
    s = raw.strip()
    low = s.lower()
    if RX_OPEN.match(low):
        return YM(as_of.year, as_of.month, "month", s, True, "present" if low == "present" else "present_alt")
    m = re.match(r"^(" + MONTH + r")(\.?),?\s*('?)(\d{4}|\d{2})$", low)
    if m:
        name, dot, apos, yr = m.group(1), m.group(2), m.group(3), m.group(4)
        month = _MONTHS[name[:3]]
        if len(yr) == 2:
            y = int(yr)
            year = 2000 + y if y <= as_of.year % 100 else 1900 + y
            return YM(year, month, "month", s, False, "apostrophe_year")
        if apos:
            return YM(int(yr), month, "month", s, False, "apostrophe_year")
        if dot:
            cls = "mon_dot_yyyy"
        elif name == "may":
            cls = "may"
        elif len(name) <= 4 and name not in ("june", "july"):
            cls = "mon_yyyy"
        else:
            cls = "month_yyyy"
        return YM(int(yr), month, "month", s, False, cls)
    m = re.match(r"^(\d{1,2})([/.-])(\d{4})$", low)
    if m:
        cls = "mm_yyyy" if (m.group(2) == "/" and len(m.group(1)) == 2) else \
              ("m_yyyy" if m.group(2) == "/" else "mm_yyyy_alt")
        return YM(int(m.group(3)), int(m.group(1)), "month", s, False, cls)
    m = re.match(r"^(\d{4})[/.-](\d{2})$", low)
    if m:
        return YM(int(m.group(1)), int(m.group(2)), "month", s, False, "yyyy_mm")
    m = re.match(r"^(spring|summer|fall|autumn|winter)\s(\d{4})$", low)
    if m:
        return YM(int(m.group(2)), _SEASON[m.group(1)], "month", s, False, "season")
    m = re.match(r"^(\d{4})$", low)
    if m:
        return YM(int(m.group(1)), 1, "year", s, False, "yyyy")
    return None


def find_range(text: str, as_of: date) -> DateRange | None:
    m = RX_RANGE.search(text)
    if not m:
        return None
    sep = m.group("sep").strip().lower()
    return DateRange(parse_date(m.group("start"), as_of), parse_date(m.group("end"), as_of),
                     "word" if sep.isalpha() else "dash", m.span(), m.group())


def find_dates(text: str, as_of: date) -> list[tuple[YM, tuple[int, int]]]:
    out = []
    for m in RX_DATE.finditer(text):
        ym = parse_date(m.group(), as_of)
        if ym:
            out.append((ym, m.span()))
    for m in re.finditer(r"\b" + OPEN + r"\b", text, re.I):
        ym = parse_date(m.group(), as_of)
        if ym:
            out.append((ym, m.span()))
    return sorted(out, key=lambda x: x[1])


def month_set(start: YM, end: YM) -> set[int]:
    return set(range(start.idx, end.idx + 1))
