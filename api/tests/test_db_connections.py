"""Tests for how many database connections a classification run opens.

psycopg.connect is replaced with a counting fake, so these tests never touch a
real database.
"""

import psycopg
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
        self.connections = []
        self.failing_doc_ids = set()

    def connect(self, *args, autocommit=False, **kwargs):
        self.connections_opened += 1
        connection = FakeConnection(self, autocommit)
        self.connections.append(connection)
        return connection


class FakeConnection:
    def __init__(self, database, autocommit):
        self.database = database
        self.autocommit = autocommit
        self.closed = False

    def cursor(self):
        return FakeCursor(self.database)

    def commit(self):
        pass

    def close(self):
        self.closed = True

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
            if doc_id in self.database.failing_doc_ids:
                raise psycopg.OperationalError(f"simulated failure on document {doc_id}")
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


def test_classify_pending_session_autocommits_so_no_transaction_stays_open(fake_db):
    classifier.classify_pending(limit=DOC_COUNT)

    assert fake_db.connections[0].autocommit is True


def test_one_failing_document_does_not_stop_the_batch(fake_db):
    fake_db.failing_doc_ids = {5}

    results = classifier.classify_pending(limit=DOC_COUNT)

    assert len(results) == DOC_COUNT - 1
    assert fake_db.docs[5]["doc_type"] is None
    assert fake_db.docs[6]["doc_type"] == "pay_stub"


def test_a_lost_connection_stops_the_batch(fake_db, monkeypatch):
    fake_db.failing_doc_ids = {5}
    original_execute = FakeCursor.execute

    def execute_then_drop_connection(cursor, sql, params=()):
        try:
            original_execute(cursor, sql, params)
        except psycopg.OperationalError:
            fake_db.connections[0].closed = True
            raise

    monkeypatch.setattr(FakeCursor, "execute", execute_then_drop_connection)

    with pytest.raises(psycopg.OperationalError):
        classifier.classify_pending(limit=DOC_COUNT)

    assert fake_db.docs[6]["doc_type"] is None
