"""Tests for the document routes that call into the model services."""

import pytest
from fastapi import HTTPException

from app.routes import documents
from app.services import extractor
from app.services.model_json import ModelResponseError


def test_extract_route_returns_502_when_the_reply_is_unparseable(monkeypatch):
    def fail(doc_id):
        raise ModelResponseError("no JSON object found in model reply")

    monkeypatch.setattr(extractor, "extract_fields", fail)

    with pytest.raises(HTTPException) as excinfo:
        documents.extract(3)

    assert excinfo.value.status_code == 502
    assert excinfo.value.detail == "extraction failed"


def test_extract_route_returns_the_fields_on_success(monkeypatch):
    monkeypatch.setattr(extractor, "extract_fields", lambda doc_id: {"employer": "ACME"})

    assert documents.extract(3) == {"employer": "ACME"}
