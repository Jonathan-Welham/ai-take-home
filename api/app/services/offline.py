"""
Offline classification and extraction.

This is the original implementation, from before the model was wired in. It is
still the default path: it needs no credentials, it is deterministic, and it is
fast enough that nobody has had a reason to turn it off for local work.

It is deliberately crude. Classification is keyword matching and extraction is
a handful of regexes. Neither is meant to be accurate -- they are meant to keep
the application usable end to end without an API key.
"""

import re
from collections.abc import Callable

# Ordered most specific first. The first rule whose keywords all appear wins,
# so 'w2' has to be checked before the generic wage keywords.
_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("w2",                     ("w-2",)),
    ("w2",                     ("wage and tax statement",)),
    ("counseling_certificate", ("counseling",)),
    ("photo_id",               ("driver license",)),
    ("photo_id",               ("identification card",)),
    ("property_tax_bill",      ("parcel",)),
    ("property_tax_bill",      ("tax bill",)),
    ("property_tax_bill",      ("property tax",)),
    ("homeowners_insurance",   ("policy", "coverage")),
    ("homeowners_insurance",   ("policy", "premium")),
    ("pay_stub",               ("pay period",)),
    ("pay_stub",               ("earnings statement",)),
    ("pay_stub",               ("payroll",)),
    ("bank_statement",         ("statement", "balance")),
]

# Rough confidence per type. A keyword hit on a distinctive phrase is worth
# more than one on a common word.
_CONFIDENCE = {
    "w2": 0.82,
    "counseling_certificate": 0.80,
    "photo_id": 0.86,
    "property_tax_bill": 0.78,
    "homeowners_insurance": 0.74,
    "pay_stub": 0.77,
    "bank_statement": 0.71,
    "other": 0.30,
}


def classify(content: str) -> tuple[str, float]:
    """Guess a document type from its text.

    Returns (doc_type, confidence). Falls back to ('other', 0.30) when no rule
    matches, which is most of the time for anything unusual.
    """
    text = (content or "").lower()

    for doc_type, keywords in _RULES:
        if all(k in text for k in keywords):
            return doc_type, _CONFIDENCE[doc_type]

    return "other", _CONFIDENCE["other"]


_DATE = r"(\d{1,2}/\d{1,2}/\d{4})"
_MONEY = r"([\d,]+\.\d{2})"
_AMOUNT = r"([\d,]+(?:\.\d{2})?)"


def _lines(content: str) -> list[str]:
    return [ln.strip() for ln in (content or "").splitlines() if ln.strip()]


def _first_line(content: str) -> str | None:
    """Issuer name: documents open with the institution or employer."""
    lines = _lines(content)
    return lines[0] if lines else None


def _line_after_header(content: str) -> str | None:
    """Holder name on an ID: the line right after the 'driver license' header."""
    lines = _lines(content)
    for i, line in enumerate(lines[:-1]):
        if re.search(r"driver licen[sc]e|identification card", line, re.IGNORECASE):
            return lines[i + 1]
    return None


def _w2_employer(content: str) -> str | None:
    """Explicit 'Employer X', else the all-caps name line following the wages."""
    match = re.search(r"employer[:\s]+(.+)", content or "", re.IGNORECASE)
    if match:
        return match.group(1).strip()
    lines = _lines(content)
    for i, line in enumerate(lines):
        if re.match(r"wages", line, re.IGNORECASE) and i + 1 < len(lines):
            nxt = lines[i + 1]
            if nxt.isupper() and not re.search(r"\d", nxt):
                return nxt
    return None


# Field extractors, by document type. Each field is a regex (first group is the
# value) or a callable taking the content. Several regexes are tried in order,
# so one field can cover the layout variants seen in real documents.
_Extractor = str | tuple[str, ...] | Callable[[str], str | None]
_PATTERNS: dict[str, dict[str, _Extractor]] = {
    "pay_stub": {
        "employer": _first_line,
        "gross_pay": rf"(?<!ytd\s)\bgross(?:\s+pay)?[:\s]+{_MONEY}",
        "net_pay": rf"(?<!ytd\s)\bnet(?:\s+pay)?[:\s]+{_MONEY}",
        # Last date on the period line, so a range yields its end.
        "period_end": rf"(?:pay\s+period|period(?:\s+ending)?|pay\s+date)[^\n]*?{_DATE}[^\n\d/]*$",
    },
    "w2": {
        "employer": _w2_employer,
        "wages": rf"wages[^\d]{{0,40}}{_MONEY}",
        "tax_year": r"(?:w-?2|wage and tax statement)[^\n\d]*(20\d{2})",
    },
    "bank_statement": {
        "institution": _first_line,
        "ending_balance": (
            rf"ending(?:\s+balance)?[:\s]+{_MONEY}",
            rf"(?<!beginning\s)balance[:\s]+{_MONEY}",
        ),
        "account_last4": r"(?:ending|\*{2,})\s*(\d{4})\b",
    },
    "photo_id": {
        "full_name": _line_after_header,
        "date_of_birth": rf"dob[:\s]+{_DATE}",
        "expires": rf"\bexp(?:ires?)?[:\s]+{_DATE}",
    },
    "homeowners_insurance": {
        "policy_number": r"policy\s*(?:no\.?|number)?[:\s]*([A-Z]{2}-?\d{4,})",
        "coverage_amount": rf"(?:coverage(?:\s+a)?|dwelling(?:\s+coverage)?)[:\s]+{_AMOUNT}",
        "annual_premium": rf"premium[:\s]+{_AMOUNT}",
    },
    "property_tax_bill": {
        "parcel": r"(?:parcel|pin)[:\s]+([\d\-]+)",
        "annual_tax": rf"(?:annual\s+tax|total\s+due|amount|total)[:\s]+{_MONEY}",
    },
    "counseling_certificate": {
        "agency": r"agency[:\s]+(.+)",
        "completed_on": rf"(?:completed|date)[:\s]+{_DATE}",
    },
}


def _find(extractor: _Extractor, content: str) -> str | None:
    if callable(extractor):
        return extractor(content)
    for pattern in (extractor,) if isinstance(extractor, str) else extractor:
        match = re.search(pattern, content, re.IGNORECASE | re.MULTILINE)
        if match:
            return match.group(1).strip()
    return None


def extract(doc_type: str, content: str) -> dict:
    """Pull whatever fields the extractors can find for this document type.

    Returns a dict of field name to string value. Fields that are not found are
    left out entirely rather than set to None -- a missing key and a null value
    mean different things downstream.
    """
    found = {}

    for field, extractor in _PATTERNS.get(doc_type, {}).items():
        value = _find(extractor, content or "")
        if value:
            found[field] = value.replace(",", "") if re.fullmatch(r"[\d,.]+", value) else value

    return found
