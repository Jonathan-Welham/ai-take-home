"""Tests for parsing JSON objects out of model replies."""

import pytest

from app.services.model_json import ModelResponseError, parse_json_object

PAY_STUB_JSON = '{"doc_type": "pay_stub", "confidence": 0.92}'


def test_bare_json_is_parsed():
    assert parse_json_object(PAY_STUB_JSON) == {"doc_type": "pay_stub", "confidence": 0.92}


def test_json_fence_is_unwrapped():
    raw = f"```json\n{PAY_STUB_JSON}\n```"
    assert parse_json_object(raw) == {"doc_type": "pay_stub", "confidence": 0.92}


def test_bare_fence_is_unwrapped():
    raw = f"```\n{PAY_STUB_JSON}\n```"
    assert parse_json_object(raw) == {"doc_type": "pay_stub", "confidence": 0.92}


def test_preamble_then_fence_is_unwrapped():
    raw = f"Here is the classification you asked for:\n\n```json\n{PAY_STUB_JSON}\n```"
    assert parse_json_object(raw) == {"doc_type": "pay_stub", "confidence": 0.92}


def test_preamble_then_bare_json_with_trailing_prose_is_parsed():
    raw = f"The document is a pay stub. {PAY_STUB_JSON} Let me know if you need more."
    assert parse_json_object(raw) == {"doc_type": "pay_stub", "confidence": 0.92}


def test_nested_braces_inside_string_values_are_kept_whole():
    raw = 'Result: {"doc_type": "other", "note": "saw {placeholder} and } brace", "confidence": 0.4}'
    assert parse_json_object(raw) == {
        "doc_type": "other",
        "note": "saw {placeholder} and } brace",
        "confidence": 0.4,
    }


def test_nested_object_values_are_kept():
    raw = '```json\n{"fields": {"gross_pay": "2,400.00"}, "doc_type": "pay_stub"}\n```'
    assert parse_json_object(raw) == {
        "fields": {"gross_pay": "2,400.00"},
        "doc_type": "pay_stub",
    }


def test_leading_and_trailing_whitespace_is_ignored():
    assert parse_json_object(f"\n\n   {PAY_STUB_JSON}  \n") == {
        "doc_type": "pay_stub",
        "confidence": 0.92,
    }


def test_fence_tag_is_case_insensitive():
    raw = f"```JSON\n{PAY_STUB_JSON}\n```"
    assert parse_json_object(raw) == {"doc_type": "pay_stub", "confidence": 0.92}


def test_first_object_wins_when_reply_holds_two():
    raw = '{"doc_type": "w2", "confidence": 0.8} and then {"doc_type": "other", "confidence": 0.1}'
    assert parse_json_object(raw) == {"doc_type": "w2", "confidence": 0.8}


def test_fenced_object_wins_over_an_object_in_the_preamble():
    raw = f'The format is {{"example": true}}.\n```json\n{PAY_STUB_JSON}\n```'
    assert parse_json_object(raw) == {"doc_type": "pay_stub", "confidence": 0.92}


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "not json at all",
        "```json\nnot json either\n```",
        '{"doc_type": "pay_stub", "confidence": ',
    ],
)
def test_reply_without_an_object_raises(raw):
    with pytest.raises(ModelResponseError):
        parse_json_object(raw)


def test_json_array_raises():
    with pytest.raises(ModelResponseError):
        parse_json_object('["pay_stub", 0.9]')


def test_fenced_json_array_raises():
    with pytest.raises(ModelResponseError):
        parse_json_object('```json\n["pay_stub", 0.9]\n```')


def test_bare_number_raises():
    with pytest.raises(ModelResponseError):
        parse_json_object("42")


def test_error_message_does_not_echo_the_reply():
    secret = "CONFIDENTIAL-BORROWER-NAME-123"
    with pytest.raises(ModelResponseError) as excinfo:
        parse_json_object(f"oops {secret}")
    assert secret not in str(excinfo.value)
