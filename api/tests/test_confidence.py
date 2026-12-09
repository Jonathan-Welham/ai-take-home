"""Tests for parsing stored confidence values (formats taken from the seed)."""

import pytest

from app.utils.confidence import parse_confidence


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("0.94", 0.94),
        ("0.9", 0.9),
        (".9", 0.9),
        ("88%", 0.88),
        ("95%", 0.95),
        ("88 %", 0.88),
        (" 0.71 ", 0.71),
        ("0", 0.0),
        ("1", 1.0),
        ("100%", 1.0),
        (0.94, 0.94),
        (1, 1.0),
    ],
)
def test_readable_values_become_fractions(raw, expected):
    assert parse_confidence(raw) == pytest.approx(expected)


@pytest.mark.parametrize(
    "raw",
    [None, "", "   ", "abc", "94", "1.5", "150%", "-0.1", "0.9.1", "nan", True, float("nan"), float("inf")],
)
def test_unreadable_values_return_none(raw):
    assert parse_confidence(raw) is None
