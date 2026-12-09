"""Tests for the classification service."""

from types import SimpleNamespace

import pytest

from app.services import classifier, offline
from app.prompts import build_classification_prompt, DOC_TYPES


class _FakeMessages:
    def __init__(self, reply_text):
        self._reply_text = reply_text

    def create(self, **kwargs):
        return SimpleNamespace(content=[SimpleNamespace(text=self._reply_text)])


class _FakeClient:
    def __init__(self, reply_text):
        self.messages = _FakeMessages(reply_text)


DOC = {"id": 7, "filename": "stub.pdf", "content": "ACME PAYROLL Gross 2400.00"}


def test_offline_classify_returns_a_result():
    """The offline classifier should return something for any document."""
    doc_type, confidence = offline.classify(
        "ACME PAYROLL Pay Period 01/01 Gross 2400.00"
    )
    assert doc_type is not None


def test_prompt_includes_the_document_content():
    prompt = build_classification_prompt("scan.pdf", "FIRST MERIDIAN BANK balance 100")
    assert "FIRST MERIDIAN BANK" in prompt
    assert "scan.pdf" in prompt


def test_all_doc_types_appear_in_the_prompt():
    """Every type the classifier may return should be described in the prompt."""
    prompt = build_classification_prompt("x.pdf", "content")
    for doc_type in DOC_TYPES:
        assert doc_type in prompt


@pytest.mark.parametrize("confidence", ["0.94", "88%", 0.9, 0.76])
def test_needs_review_accepts_confidence_above_the_threshold(confidence, monkeypatch):
    monkeypatch.setattr(classifier, "CONFIDENCE_THRESHOLD", 0.75)
    assert classifier.needs_review(confidence) is False


@pytest.mark.parametrize("confidence", ["0.75", 0.75, "75%", "0.71", 0.3])
def test_needs_review_flags_confidence_at_or_below_the_threshold(confidence, monkeypatch):
    monkeypatch.setattr(classifier, "CONFIDENCE_THRESHOLD", 0.75)
    assert classifier.needs_review(confidence) is True


@pytest.mark.parametrize("confidence", [None, "", "abc", "94", "1.5"])
def test_needs_review_flags_unreadable_confidence(confidence):
    assert classifier.needs_review(confidence) is True


def test_needs_review_handles_a_float_straight_from_the_classifier():
    """Regression: this used to raise TypeError (float <= str)."""
    assert classifier.needs_review(0.99) is False


def test_validate_accepts_a_good_classification():
    parsed = {"doc_type": "pay_stub", "confidence": 0.92}
    assert classifier._validate_classification(parsed) == {
        "doc_type": "pay_stub",
        "confidence": 0.92,
    }


def test_validate_rejects_a_doc_type_not_in_the_list():
    parsed = {"doc_type": "invoice", "confidence": 0.9}
    assert classifier._validate_classification(parsed) is None


def test_validate_rejects_a_missing_doc_type():
    assert classifier._validate_classification({"confidence": 0.9}) is None


def test_validate_coerces_a_numeric_string_confidence():
    parsed = {"doc_type": "w2", "confidence": "0.9"}
    assert classifier._validate_classification(parsed) == {
        "doc_type": "w2",
        "confidence": 0.9,
    }


def test_validate_rejects_confidence_above_one():
    parsed = {"doc_type": "w2", "confidence": 1.5}
    assert classifier._validate_classification(parsed) is None


def test_validate_rejects_negative_confidence():
    parsed = {"doc_type": "w2", "confidence": -0.1}
    assert classifier._validate_classification(parsed) is None


def test_validate_rejects_a_non_numeric_confidence():
    parsed = {"doc_type": "w2", "confidence": "high"}
    assert classifier._validate_classification(parsed) is None


def test_validate_rejects_a_missing_confidence():
    assert classifier._validate_classification({"doc_type": "w2"}) is None


def test_validate_rejects_a_boolean_confidence():
    parsed = {"doc_type": "w2", "confidence": True}
    assert classifier._validate_classification(parsed) is None


def test_classify_with_model_accepts_a_fenced_reply(monkeypatch):
    reply = '```json\n{"doc_type": "pay_stub", "confidence": 0.88}\n```'
    monkeypatch.setattr(classifier, "client", _FakeClient(reply))

    assert classifier._classify_with_model(DOC) == {
        "doc_type": "pay_stub",
        "confidence": 0.88,
    }


def test_classify_with_model_accepts_preamble_before_json(monkeypatch):
    reply = 'Sure. {"doc_type": "w2", "confidence": "0.7"}'
    monkeypatch.setattr(classifier, "client", _FakeClient(reply))

    assert classifier._classify_with_model(DOC) == {"doc_type": "w2", "confidence": 0.7}


def test_classify_with_model_returns_none_when_reply_has_no_object(monkeypatch):
    monkeypatch.setattr(classifier, "client", _FakeClient("I cannot tell."))

    assert classifier._classify_with_model(DOC) is None


def test_classify_with_model_returns_none_for_an_invalid_classification(monkeypatch):
    reply = '{"doc_type": "pay_stub", "confidence": 1.5}'
    monkeypatch.setattr(classifier, "client", _FakeClient(reply))

    assert classifier._classify_with_model(DOC) is None
