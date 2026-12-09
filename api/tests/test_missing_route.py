"""Tests for GET /loans/{id}/missing with the database mocked out."""

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app

LOAN_FILE_ROWS = {
    1: {"id": 1, "reference": "LF-10027", "borrower_name": "Augustin Delacroix", "product": None},
    2: {"id": 2, "reference": "LF-20001", "borrower_name": "Priya Raghunathan", "product": "forward"},
}

DOCUMENT_ROWS = {
    1: [{"id": 11, "doc_type": "pay_stub"}, {"id": 12, "doc_type": None}],
    2: [{"id": 21, "doc_type": "pay_stub"}, {"id": 22, "doc_type": "w2"}],
}

CHECKLIST_ROWS = {
    "forward": [{"doc_type": "pay_stub"}, {"doc_type": "w2"}, {"doc_type": "bank_statement"}],
}


@pytest.fixture
def client(monkeypatch):
    def fake_query(sql, params=()):
        if "FROM loan_file" in sql:
            return [LOAN_FILE_ROWS[params[0]]] if params[0] in LOAN_FILE_ROWS else []
        if "FROM document" in sql:
            return DOCUMENT_ROWS[params[0]]
        if "FROM checklist_item" in sql:
            return CHECKLIST_ROWS[params[0]]
        raise AssertionError(f"unexpected query: {sql}")

    monkeypatch.setattr(db, "query", fake_query)
    return TestClient(app)


def test_lf_10027_with_unknown_product_reports_cannot_evaluate(client):
    body = client.get("/loans/1/missing").json()
    assert body["status"] == "cannot_evaluate"
    assert body["reasons"] == ["product_unknown", "unclassified_documents"]
    assert body["unclassified_document_ids"] == [12]
    assert body["missing"] == []


def test_lf_10027_keeps_the_original_response_keys(client):
    body = client.get("/loans/1/missing").json()
    assert body["loan_file_id"] == 1
    assert body["reference"] == "LF-10027"
    assert body["product"] is None


def test_lf_10027_never_queries_the_checklist(monkeypatch):
    queried = []

    def fake_query(sql, params=()):
        queried.append(sql)
        if "FROM loan_file" in sql:
            return [LOAN_FILE_ROWS[1]]
        return DOCUMENT_ROWS[1]

    monkeypatch.setattr(db, "query", fake_query)
    TestClient(app).get("/loans/1/missing")
    assert not any("checklist_item" in sql for sql in queried)


def test_known_product_reports_missing_documents_as_incomplete(client):
    body = client.get("/loans/2/missing").json()
    assert body["status"] == "incomplete"
    assert body["missing"] == ["bank_statement"]
    assert body["reasons"] == ["required_documents_missing"]
    assert body["unclassified_document_ids"] == []
    assert body["product"] == "forward"


def test_unknown_loan_file_is_404(client):
    response = client.get("/loans/999/missing")
    assert response.status_code == 404
