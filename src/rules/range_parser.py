"""Deterministic parser for printed lab reference ranges."""

from __future__ import annotations

import re
from dataclasses import dataclass

_TWO_SIDED_RE = re.compile(
    r"^\s*([0-9]+(?:\.[0-9]+)?)\s*[-–]\s*([0-9]+(?:\.[0-9]+)?)(?:\s+([A-Za-z0-9^/%+.-]+))?\s*$"
)
_ONE_SIDED_RE = re.compile(
    r"^\s*(<=|>=|<|>|up\s+to)\s*([0-9]+(?:\.[0-9]+)?)(?:\s+([A-Za-z0-9^/%+.-]+))?\s*$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ParsedRange:
    """Structured representation of a one-sided or two-sided reference range."""

    low: float | None
    high: float | None
    low_inclusive: bool = True
    high_inclusive: bool = True
    unit: str = ""


def parse_printed_range(raw: str | None) -> ParsedRange | None:
    """Parse supported numeric reference range strings; return None if qualitative/invalid."""
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None

    m2 = _TWO_SIDED_RE.match(text)
    if m2:
        return ParsedRange(
            low=float(m2.group(1)),
            high=float(m2.group(2)),
            low_inclusive=True,
            high_inclusive=True,
            unit=(m2.group(3) or "").strip(),
        )

    m1 = _ONE_SIDED_RE.match(text)
    if m1:
        op = re.sub(r"\s+", " ", m1.group(1).strip().lower())
        val = float(m1.group(2))
        unit = (m1.group(3) or "").strip()
        if op in ("<=", "up to"):
            return ParsedRange(low=None, high=val, high_inclusive=True, unit=unit)
        if op == "<":
            return ParsedRange(low=None, high=val, high_inclusive=False, unit=unit)
        if op == ">=":
            return ParsedRange(low=val, high=None, low_inclusive=True, unit=unit)
        if op == ">":
            return ParsedRange(low=val, high=None, low_inclusive=False, unit=unit)

    return None
