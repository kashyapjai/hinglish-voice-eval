"""Rule-based entity extraction for phone, amount, date and name.

The mock agent uses these. They are also useful as a baseline when checking
what a real agent extracted, but the scorer itself only compares the agent's
entities against the expected ones -- it does not re-extract from the reply.
"""

from __future__ import annotations

import re
from typing import Optional

# Indian mobile: optional +91 / 0 prefix, starts 6-9, spaces/dashes allowed.
_PHONE = re.compile(r"(?:\+?91[\s\-]?|0)?([6-9](?:[\s\-]?\d){9})\b")

_MULTIPLIERS = {
    "lakh": 100_000, "lac": 100_000, "lakhs": 100_000,
    "hazaar": 1_000, "hazar": 1_000, "thousand": 1_000, "k": 1_000,
    "crore": 10_000_000, "cr": 10_000_000,
}

_AMOUNT = re.compile(
    r"(?:₹|rs\.?|inr|rupees?|rupaye|rupay)\s*([\d,]+(?:\.\d+)?)"
    r"|([\d,]+(?:\.\d+)?)\s*(lakh|lakhs|lac|hazaar|hazar|thousand|crore|cr|k|rupees?|rupaye|rupay)\b",
    re.IGNORECASE,
)

_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7,
    "jul": 7, "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}

_DATE_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_DATE_DMY = re.compile(r"\b(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})\b")
_DATE_WORDS = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + "|".join(_MONTHS) + r")\b(?:\s+(\d{4}))?",
    re.IGNORECASE,
)
_DATE_WORDS_REV = re.compile(
    r"\b(" + "|".join(_MONTHS) + r")\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s+(\d{4}))?",
    re.IGNORECASE,
)

_RELATIVE_DATES = [
    (re.compile(r"\bparso\b|परसों", re.IGNORECASE), "day_after_tomorrow"),
    (re.compile(r"\bkal\b|\btomorrow\b|कल", re.IGNORECASE), "tomorrow"),
    (re.compile(r"\baaj\b|\btoday\b|आज", re.IGNORECASE), "today"),
]

_NAME_PATTERNS = [
    re.compile(r"mera naam\s+([A-Za-z]+(?:\s+[A-Za-z]+)?)\s+hai", re.IGNORECASE),
    re.compile(r"मेरा नाम\s+(\S+(?:\s+\S+)?)\s+है"),
    re.compile(r"my name is\s+([A-Za-z]+(?:\s+[A-Za-z]+)?)", re.IGNORECASE),
    re.compile(r"\bmain\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+bol\s+rah", re.IGNORECASE),
    re.compile(r"\bi am\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)"),
]

_NAME_STOPWORDS = {"hai", "bol", "raha", "rahi", "from", "calling"}


def extract_phone(text: str) -> Optional[str]:
    """Return the 10-digit mobile number, or None."""
    m = _PHONE.search(text)
    if not m:
        return None
    digits = re.sub(r"\D", "", m.group(1))
    return digits if len(digits) == 10 else None


def extract_amount(text: str) -> Optional[int]:
    """Return the amount in rupees as an int, or None.

    Handles 'Rs 4,999', '₹4999', '4999 rupees', '50 hazaar', '2 lakh', '5k'.
    """
    m = _AMOUNT.search(text)
    if not m:
        return None
    if m.group(1):
        return int(float(m.group(1).replace(",", "")))
    value = float(m.group(2).replace(",", ""))
    unit = m.group(3).lower()
    return int(value * _MULTIPLIERS.get(unit, 1))


def extract_date(text: str) -> Optional[str]:
    """Return an ISO date, or 'today'/'tomorrow'/'day_after_tomorrow'.

    Relative words are kept as tokens instead of being resolved against
    today's date, so test cases do not rot overnight.
    """
    m = _DATE_ISO.search(text)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = _DATE_DMY.search(text)
    if m:
        return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    m = _DATE_WORDS.search(text)
    if m:
        year = m.group(3)
        month = _MONTHS[m.group(2).lower()]
        day = int(m.group(1))
        return f"{year}-{month:02d}-{day:02d}" if year else f"{month:02d}-{day:02d}"
    m = _DATE_WORDS_REV.search(text)
    if m:
        year = m.group(3)
        month = _MONTHS[m.group(1).lower()]
        day = int(m.group(2))
        return f"{year}-{month:02d}-{day:02d}" if year else f"{month:02d}-{day:02d}"
    for pattern, token in _RELATIVE_DATES:
        if pattern.search(text):
            return token
    return None


def extract_name(text: str) -> Optional[str]:
    """Extract a name from common self-introduction patterns only."""
    for pattern in _NAME_PATTERNS:
        m = pattern.search(text)
        if m:
            words = [w for w in m.group(1).strip().split()
                     if w.lower() not in _NAME_STOPWORDS]
            if words:
                return " ".join(words)
    return None


def extract_entities(text: str) -> dict:
    """Extract all supported entities; missing ones are left out."""
    found = {
        "phone": extract_phone(text),
        "amount": extract_amount(text),
        "date": extract_date(text),
        "name": extract_name(text),
    }
    return {k: v for k, v in found.items() if v is not None}
