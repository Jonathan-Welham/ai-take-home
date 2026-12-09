"""Tests for the needs_review flag the API adds to document rows."""

from datetime import datetime

from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.services import classifier

client = TestClient(app)

LOAN = {"id": 2, "reference": "LF-10022", "borrower_name": "Desmond Okonkwo", "product": "reverse"}
DOCS = [
    {"id": 6, "filename": "doc1.pdf", "doc_type": "counseling_certificate", "confidence": "0.88", "uploaded_at": datetime(2026, 8, 3)},
    {"id": 7, "filename": "doc2.pdf", "doc_type": "property_tax_bill", "confidence": "88%", "uploaded_at": datetime(2026, 8, 3)},
    {"id": 99, "filename": "low.pdf", "doc_type": "bank_statement", "confidence": "0.71", "uploaded_at": datetime(2026, 8, 3)},
    {"id": 9, "filename": "unknown_scan.pdf", "doc_type": None, "confidence": None, "uploaded_at": datetime(2026, 8, 5)},
]


def test_classified_low_confidence_document_needs_review():
    doc = classifier.with_review_flag({"doc_type": "w2", "confidence": "0.75"})
    assert doc["needs_review"] is True


def test_unclassified_document_is_not_flagged_for_review():
    doc = classifier.with_review_flag({"doc_type": None, "confidence": None})
    assert doc["needs_review"] is False


def test_get_loan_flags_each_document(monkeypatch):
    def fake_query(sql, params=()):
        return [dict(LOAN)] if "FROM loan_file" in sql else [dict(d) for d in DOCS]

    monkeypatch.setattr(db, "query", fake_query)
    monkeypatch.setattr(classifier, "CONFIDENCE_THRESHOLD", 0.75)

    flags = {d["id"]: d["needs_review"] for d in client.get("/loans/2").json()["documents"]}

    assert flags == {6: False, 7: False, 99: True, 9: False}


def test_list_documents_flags_each_document(monkeypatch):
    monkeypatch.setattr(db, "query", lambda sql, params=(): [dict(d) for d in DOCS])
    monkeypatch.setattr(classifier, "CONFIDENCE_THRESHOLD", 0.75)

    body = client.get("/documents?loan_file_id=2").json()

    assert [d["needs_review"] for d in body] == [False, False, True, False]
