"""Tests for the checklist verdict rules."""

from app.services import checklist
from app.services.checklist import Reason, Status

FORWARD_REQUIRED = ["pay_stub", "w2", "bank_statement"]


def test_file_with_every_required_type_is_complete():
    documents = [
        {"id": 1, "doc_type": "pay_stub"},
        {"id": 2, "doc_type": "w2"},
        {"id": 3, "doc_type": "bank_statement"},
    ]
    verdict = checklist.evaluate("forward", FORWARD_REQUIRED, documents)
    assert verdict == {
        "status": "complete",
        "missing": [],
        "reasons": [],
        "unclassified_document_ids": [],
    }


def test_duplicate_documents_of_one_type_count_once():
    documents = [
        {"id": 1, "doc_type": "pay_stub"},
        {"id": 2, "doc_type": "w2"},
        {"id": 3, "doc_type": "bank_statement"},
        {"id": 4, "doc_type": "bank_statement"},
    ]
    assert checklist.evaluate("forward", FORWARD_REQUIRED, documents)["status"] == Status.COMPLETE.value


def test_missing_required_type_is_incomplete():
    documents = [{"id": 1, "doc_type": "pay_stub"}, {"id": 2, "doc_type": "w2"}]
    verdict = checklist.evaluate("forward", FORWARD_REQUIRED, documents)
    assert verdict["status"] == "incomplete"
    assert verdict["missing"] == ["bank_statement"]
    assert verdict["reasons"] == ["required_documents_missing"]


def test_unknown_product_cannot_be_evaluated_even_with_documents_present():
    documents = [{"id": 1, "doc_type": "pay_stub"}]
    verdict = checklist.evaluate(None, [], documents)
    assert verdict == {
        "status": "cannot_evaluate",
        "missing": [],
        "reasons": ["product_unknown"],
        "unclassified_document_ids": [],
    }


def test_product_with_no_checklist_cannot_be_evaluated():
    verdict = checklist.evaluate("mystery", [], [{"id": 1, "doc_type": "pay_stub"}])
    assert verdict["status"] == Status.CANNOT_EVALUATE.value
    assert verdict["reasons"] == [Reason.PRODUCT_UNKNOWN.value]


def test_lf_10027_shape_is_cannot_evaluate_not_complete():
    documents = [
        {"id": 11, "doc_type": "pay_stub"},
        {"id": 12, "doc_type": None},
    ]
    verdict = checklist.evaluate(None, [], documents)
    assert verdict == {
        "status": "cannot_evaluate",
        "missing": [],
        "reasons": ["product_unknown", "unclassified_documents"],
        "unclassified_document_ids": [12],
    }


def test_unclassified_document_blocks_complete_when_required_types_are_present():
    documents = [
        {"id": 1, "doc_type": "pay_stub"},
        {"id": 2, "doc_type": "w2"},
        {"id": 3, "doc_type": "bank_statement"},
        {"id": 4, "doc_type": None},
    ]
    verdict = checklist.evaluate("forward", FORWARD_REQUIRED, documents)
    assert verdict == {
        "status": "cannot_evaluate",
        "missing": [],
        "reasons": ["unclassified_documents"],
        "unclassified_document_ids": [4],
    }


def test_unclassified_document_never_makes_an_incomplete_file_complete():
    documents = [{"id": 1, "doc_type": "pay_stub"}, {"id": 2, "doc_type": None}]
    verdict = checklist.evaluate("forward", FORWARD_REQUIRED, documents)
    assert verdict["status"] == "incomplete"
    assert verdict["missing"] == ["w2", "bank_statement"]
    assert verdict["reasons"] == ["required_documents_missing", "unclassified_documents"]
    assert verdict["unclassified_document_ids"] == [2]


def test_file_with_no_documents_is_incomplete_for_a_known_product():
    verdict = checklist.evaluate("forward", FORWARD_REQUIRED, [])
    assert verdict["status"] == "incomplete"
    assert verdict["missing"] == FORWARD_REQUIRED
