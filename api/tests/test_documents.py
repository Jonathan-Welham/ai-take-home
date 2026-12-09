"""Tests for the document routes, with the database mocked out."""

from contextlib import contextmanager
from datetime import datetime

from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.prompts import FIELDS_BY_TYPE
from app.services import extractor

client = TestClient(app)

PAY_STUB_DOC = {
    "id": 7,
    "loan_file_id": 1,
    "filename": "stub.pdf",
    "content": "Gross Pay: 2,180.00",
    "doc_type": "pay_stub",
    "confidence": "0.77",
    "uploaded_at": datetime(2026, 1, 1),
    "classified_at": datetime(2026, 1, 2),
}

UNCLASSIFIED_DOC = {**PAY_STUB_DOC, "doc_type": None, "classified_at": None}


class FakeSessionConnection:
    """Stands in for a db.session() connection and records its transactions."""

    def __init__(self):
        self.transactions = 0
        self.in_transaction = False

    @contextmanager
    def transaction(self):
        self.transactions += 1
        self.in_transaction = True
        yield
        self.in_transaction = False


def fake_query_for(doc, extraction_rows=()):
    def query(sql, params=()):
        if "FROM document" in sql:
            return [doc]
        if "FROM extraction" in sql:
            return list(extraction_rows)
        raise AssertionError(f"unexpected query: {sql}")

    return query


def test_get_document_lists_expected_fields_for_its_type(monkeypatch):
    monkeypatch.setattr(db, "query", fake_query_for(PAY_STUB_DOC))

    body = client.get("/documents/7").json()

    assert body["expected_fields"] == FIELDS_BY_TYPE["pay_stub"]


def test_get_document_has_no_expected_fields_when_unclassified(monkeypatch):
    monkeypatch.setattr(db, "query", fake_query_for(UNCLASSIFIED_DOC))

    body = client.get("/documents/7").json()

    assert body["expected_fields"] == []


def test_get_document_includes_extracted_at_per_extraction(monkeypatch):
    rows = [
        {
            "field_name": "gross_pay",
            "field_value": "2180.00",
            "extracted_at": datetime(2026, 1, 3),
        }
    ]
    monkeypatch.setattr(db, "query", fake_query_for(PAY_STUB_DOC, rows))

    body = client.get("/documents/7").json()

    assert body["extractions"] == [
        {
            "field_name": "gross_pay",
            "field_value": "2180.00",
            "extracted_at": "2026-01-03T00:00:00",
        }
    ]


def test_extract_on_unclassified_document_returns_409(monkeypatch):
    monkeypatch.setattr(db, "query", fake_query_for(UNCLASSIFIED_DOC))

    response = client.post("/documents/7/extract")

    assert response.status_code == 409
    assert response.json()["detail"] == "document is not classified"


def test_extract_on_missing_document_returns_404(monkeypatch):
    monkeypatch.setattr(db, "query", lambda sql, params=(): [])

    response = client.post("/documents/999/extract")

    assert response.status_code == 404


def test_extract_replaces_prior_rows_in_one_transaction(monkeypatch):
    conn = FakeSessionConnection()
    statements = []

    @contextmanager
    def fake_session():
        yield conn

    def record_write(sql, params=(), *, conn=None):
        assert conn is not None, "extraction writes must use the session connection"
        assert conn.in_transaction, "extraction writes must run inside the transaction"
        statements.append(sql.strip())

    monkeypatch.setattr(db, "query", fake_query_for(PAY_STUB_DOC))
    monkeypatch.setattr(db, "session", fake_session)
    monkeypatch.setattr(db, "execute", record_write)
    monkeypatch.setattr(extractor, "USE_LIVE_MODEL", False)

    response = client.post("/documents/7/extract")

    assert response.status_code == 200
    assert conn.transactions == 1
    delete, *inserts = statements
    assert delete.startswith("DELETE FROM extraction")
    assert all(s.startswith("INSERT INTO extraction") for s in inserts)
    assert len(inserts) == len(response.json()) > 0
