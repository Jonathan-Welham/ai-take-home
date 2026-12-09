"""Tests for how many database connections a classification run opens.

psycopg.connect is replaced with a counting fake, so these tests never touch a
real database.
"""

import pytest

from app import db
from app.services import classifier

DOC_COUNT = 42
PAYROLL_TEXT = "ACME PAYROLL Pay Period 01/01 Gross 2400.00"


class FakeDatabase:
    def __init__(self, doc_count):
        self.docs = {
            doc_id: {
                "id": doc_id,
                "filename": f"doc-{doc_id}.pdf",
                "content": PAYROLL_TEXT,
                "doc_type": None,
                "confidence": None,
            }
            for doc_id in range(1, doc_count + 1)
        }
        self.connections_opened = 0

    def connect(self, *args, **kwargs):
        self.connections_opened += 1
        return FakeConnection(self)


class FakeConnection:
    def __init__(self, database):
        self.database = database

    def cursor(self):
        return FakeCursor(self.database)

    def commit(self):
        pass

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False


class FakeCursor:
    def __init__(self, database):
        self.database = database
        self.rows = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql, params=()):
        if sql.startswith("SELECT id FROM document WHERE doc_type IS NULL"):
            pending = [d for d in self.database.docs.values() if d["doc_type"] is None]
            self.rows = [{"id": d["id"]} for d in pending[: params[0]]]
        elif sql.startswith("SELECT id, filename, content"):
            doc = self.database.docs.get(params[0])
            self.rows = [dict(doc)] if doc else []
        elif sql.startswith("UPDATE document"):
            doc_type, confidence, doc_id = params
            self.database.docs[doc_id].update(doc_type=doc_type, confidence=confidence)
            self.rows = []
        else:
            raise AssertionError(f"unexpected SQL: {sql}")

    def fetchall(self):
        return self.rows


@pytest.fixture
def fake_db(monkeypatch):
    database = FakeDatabase(DOC_COUNT)
    monkeypatch.setattr(db.psycopg, "connect", database.connect)
    monkeypatch.setattr(classifier, "USE_LIVE_MODEL", False)
    return database


def test_classify_document_without_a_session_opens_two_connections_each(fake_db):
    for doc_id in range(1, DOC_COUNT + 1):
        classifier.classify_document(doc_id)

    assert fake_db.connections_opened == 2 * DOC_COUNT


def test_classify_pending_shares_one_connection_across_all_documents(fake_db):
    results = classifier.classify_pending(limit=DOC_COUNT)

    assert fake_db.connections_opened == 1
    assert len(results) == DOC_COUNT
    assert all(doc["doc_type"] == "pay_stub" for doc in fake_db.docs.values())
