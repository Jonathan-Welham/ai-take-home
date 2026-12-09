"""Reading stored confidence values.

document.confidence is TEXT and holds mixed formats ("0.94", "88%", "0.9",
NULL). This is the one place the API turns that into a number. It follows the
same rules as web/src/utils/normalize.ts so the API and the UI agree.
"""

import math
import re

_DECIMAL = re.compile(r"^\d*\.?\d+$")
_PERCENT = re.compile(r"^(\d*\.?\d+)\s*%$")


def parse_confidence(raw: str | float | int | None) -> float | None:
    """Return the confidence as a fraction in [0, 1], or None if unreadable.

    Accepts a fraction ("0.94", ".9", 0.94) or a percentage ("88%", "88 %").
    A bare number above 1 ("94") is ambiguous -- 94% or a bad fraction -- so it
    is rejected rather than guessed. Booleans are rejected too.
    """
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return _fraction_or_none(float(raw))

    text = raw.strip()
    percent = _PERCENT.match(text)
    if percent:
        return _fraction_or_none(float(percent.group(1)) / 100)
    if _DECIMAL.match(text):
        return _fraction_or_none(float(text))
    return None


def _fraction_or_none(value: float) -> float | None:
    return value if math.isfinite(value) and 0.0 <= value <= 1.0 else None
