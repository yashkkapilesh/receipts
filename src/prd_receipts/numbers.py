"""Number extraction and numeric-consistency checks ("a claim citing 20% needs a 20%")."""

from __future__ import annotations

import re
from dataclasses import dataclass

_NUM = re.compile(
    r"(?P<approx>~|≈|\babout\s|\baround\s|\bnearly\s|\balmost\s|\broughly\s|"
    r"\bapproximately\s|\bover\s|\bmore than\s|\bless than\s|\bunder\s|\bup to\s)?"
    r"(?P<cur>[$€£])?\s?"
    r"(?P<num>\d{1,3}(?:,\d{3})+|\d+)(?P<dec>\.\d+)?"
    r"(?:\s?(?P<suf>%|percent\b|pct\b|x\b|×|k\b|m\b|bn\b|b\b|million\b|billion\b|thousand\b))?",
    re.IGNORECASE,
)
_MULT = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "bn": 1e9, "b": 1e9,
         "billion": 1e9}
_DURATION_AFTER = re.compile(
    r"^(?:-|\s)?(?:day|days|week|weeks|month|months|year|years|hour|hours|minute|minutes|"
    r"min|mins|second|seconds|sec|am|pm|:\d)\b",
    re.IGNORECASE,
)
_RATIO_AFTER = re.compile(r"^\s+(?:out\s+)?of\s+\d", re.IGNORECASE)
_RATIO_BEFORE = re.compile(r"\b\d+\s+(?:out\s+)?of\s+$", re.IGNORECASE)
_MONTHS = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
           r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
_MONTH_BEFORE = re.compile(rf"\b{_MONTHS}\.?\s+$", re.IGNORECASE)
_MONTH_AFTER = re.compile(rf"^(?:st|nd|rd|th)?\s+{_MONTHS}\b", re.IGNORECASE)


@dataclass(frozen=True)
class Num:
    value: float
    unit: str  # "%", "x", "$" (any currency) or ""
    raw: str
    approx: bool = False
    decimal: bool = False

    def __str__(self) -> str:
        return self.raw


def _build(m: re.Match[str]) -> Num:
    num = m.group("num").replace(",", "")
    dec = m.group("dec") or ""
    value = float(num + dec)
    suf = (m.group("suf") or "").lower()
    unit = ""
    approx = bool(m.group("approx"))
    if suf in ("%", "percent", "pct"):
        unit = "%"
    elif suf in ("x", "×"):
        unit = "x"
    elif suf in _MULT:
        value *= _MULT[suf]
        approx = True
    if m.group("cur"):
        unit = "$"
    raw = m.group(0).strip()
    if m.group("approx"):
        raw = raw[len(m.group("approx")):].strip()
    return Num(value, unit, raw, approx, bool(dec))


def claim_numbers(text: str) -> list[Num]:
    """Numbers in a claim that a source must back up.

    Skips IDs (SUP-123, Q3, v2, d30), years, durations ("30-day"), small bare
    integers (< 10) and "N of M" ratios, which are rarely checkable verbatim.
    """
    out: list[Num] = []
    for m in _NUM.finditer(text):
        start = m.start("cur") if m.group("cur") else m.start("num")
        prev = text[start - 1] if start > 0 else " "
        if prev.isalnum() or prev in "-#_/:.":
            continue
        after = text[m.end():]
        if after[:1].isalpha() and not m.group("suf"):
            continue
        n = _build(m)
        if not n.unit:
            if _DURATION_AFTER.match(after) or _RATIO_AFTER.match(after):
                continue
            if _RATIO_BEFORE.search(text[:start]):
                continue
            if _MONTH_BEFORE.search(text[:start]) or _MONTH_AFTER.match(after):
                continue
            if not n.decimal and 1900 <= n.value <= 2100:
                continue
            if n.value < 10 and not n.approx:
                continue
        out.append(n)
    return out


def source_numbers(text: str) -> list[Num]:
    """Every number in a source passage (lenient: 'd30' yields 30)."""
    return [_build(m) for m in _NUM.finditer(text)]


def _close(claim: Num, value: float) -> bool:
    if claim.approx:
        return abs(value - claim.value) <= max(abs(claim.value) * 0.05, 0.5)
    if claim.unit == "%":
        return abs(value - claim.value) <= (0.05 if claim.decimal else 0.5)
    return abs(value - claim.value) <= max(abs(claim.value) * 0.001, 1e-9)


def matches(claim: Num, src: Num, structured: bool = False) -> bool:
    """Does a source number back up a claim number?

    ``structured`` is True for CSV/JSON sources, where a bare 0.2 or 20 in a
    "rate" column can back a 20% claim.
    """
    if claim.unit == "%":
        if src.unit == "%":
            return _close(claim, src.value)
        if structured and src.unit == "":
            if _close(claim, src.value):
                return True
            return src.decimal and src.value <= 1 and _close(claim, src.value * 100)
        return False
    if claim.unit in ("x", "$"):
        if src.unit == claim.unit or (structured and src.unit == ""):
            return _close(claim, src.value)
        return False
    return src.unit != "%" and _close(claim, src.value)


def find_missing(claim_nums: list[Num], text: str, structured: bool = False) -> list[Num]:
    """Claim numbers that do not appear in ``text``."""
    srcs = source_numbers(text)
    return [c for c in claim_nums if not any(matches(c, s, structured) for s in srcs)]


def same_unit_numbers(claim: Num, text: str, structured: bool = False) -> list[str]:
    """Numbers in the source with the claim's unit, for 'source says X' hints."""
    srcs = source_numbers(text)
    out = [s.raw for s in srcs if s.unit == claim.unit]
    if not out and structured and claim.unit:
        out = [s.raw for s in srcs if s.unit == ""]
    return out[:3]
