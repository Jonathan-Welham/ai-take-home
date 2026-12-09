"""Tests for reading the confidence threshold from the environment."""

import logging

import pytest

from app.config import DEFAULT_CONFIDENCE_THRESHOLD, parse_confidence_threshold


@pytest.mark.parametrize("raw, expected", [("0.75", 0.75), ("0.9", 0.9), (" 0.6 ", 0.6), ("0", 0.0), ("1", 1.0)])
def test_valid_threshold_is_parsed_as_a_float(raw, expected):
    assert parse_confidence_threshold(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "   "])
def test_missing_threshold_uses_the_default_quietly(raw, caplog):
    assert parse_confidence_threshold(raw) == DEFAULT_CONFIDENCE_THRESHOLD
    assert caplog.records == []


@pytest.mark.parametrize("raw", ["abc", "75%", "1.5", "-0.1", "nan"])
def test_invalid_threshold_logs_an_error_and_falls_back(raw, caplog):
    with caplog.at_level(logging.ERROR, logger="app.config"):
        assert parse_confidence_threshold(raw) == DEFAULT_CONFIDENCE_THRESHOLD

    assert any("Invalid CONFIDENCE_THRESHOLD" in r.message for r in caplog.records)


def test_bad_environment_value_does_not_stop_the_app(monkeypatch, caplog):
    """Importing config with a bad CONFIDENCE_THRESHOLD logs and keeps the default."""
    import importlib

    from app import config

    monkeypatch.setenv("CONFIDENCE_THRESHOLD", "high")
    try:
        with caplog.at_level(logging.ERROR, logger="app.config"):
            reloaded = importlib.reload(config)
        assert reloaded.CONFIDENCE_THRESHOLD == DEFAULT_CONFIDENCE_THRESHOLD
        assert any("Invalid CONFIDENCE_THRESHOLD" in r.message for r in caplog.records)
    finally:
        monkeypatch.undo()
        importlib.reload(config)
