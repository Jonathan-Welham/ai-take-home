"""Tests for the extraction service."""

from types import SimpleNamespace

import pytest

from app.services import extractor
from app.services.extractor import parse_model_json
from app.services.model_json import ModelResponseError
from app.prompts import build_extraction_prompt


class _FakeClient:
    def __init__(self, reply_text):
        self.messages = SimpleNamespace(
            create=lambda **kwargs: SimpleNamespace(
                content=[SimpleNamespace(text=reply_text)]
            )
        )


def test_parse_model_json_handles_plain_json():
    assert parse_model_json('{"employer": "ACME"}') == {"employer": "ACME"}


def test_parse_model_json_survives_garbage():
    assert parse_model_json("not json at all") == {}


def test_extract_with_model_parses_a_fenced_reply(monkeypatch):
    reply = '```json\n{"employer": "ACME", "gross_pay": "2,400.00"}\n```'
    monkeypatch.setattr(extractor, "_client", _FakeClient(reply))

    doc = {"doc_type": "pay_stub", "content": "ACME PAYROLL"}
    assert extractor._extract_with_model(doc) == {
        "employer": "ACME",
        "gross_pay": "2,400.00",
    }


def test_extract_with_model_raises_when_reply_has_no_object(monkeypatch):
    monkeypatch.setattr(extractor, "_client", _FakeClient("I could not read it."))

    doc = {"doc_type": "pay_stub", "content": "ACME PAYROLL"}
    with pytest.raises(ModelResponseError):
        extractor._extract_with_model(doc)


def test_extraction_prompt_lists_the_right_fields():
    prompt = build_extraction_prompt("pay_stub", "some content")
    assert "gross_pay" in prompt
    assert "employer" in prompt


def test_extraction_prompt_for_unknown_type():
    prompt = build_extraction_prompt("something_new", "content")
    assert prompt is not None
