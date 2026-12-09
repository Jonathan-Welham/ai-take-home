"""
Field extraction service.

Once a document has been classified, this pulls the handful of structured
fields the checklist cares about out of the document text and writes them to
the extraction table.

Historically this ran as a nightly batch job over every document in the
system. It now runs on demand, one document at a time, triggered from the
document detail route.
"""

import logging

import anthropic

from app.config import ANTHROPIC_API_KEY, CLASSIFIER_MODEL, USE_LIVE_MODEL
from app.prompts import build_extraction_prompt
from app.services import offline
from app.services.model_json import ModelResponseError, parse_json_object
from app import db

logger = logging.getLogger(__name__)

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY) if USE_LIVE_MODEL else None


class DocumentNotFoundError(Exception):
    """The document to extract from does not exist."""


class DocumentNotClassifiedError(Exception):
    """The document has no type yet, so there is no field list to extract."""


def parse_model_json(raw: str) -> dict:
    """Legacy wrapper: return the JSON object in a model reply, or {} if none.

    This cannot tell "no fields" from "unparseable reply", so it is not used by
    the extraction path. New code should call parse_json_object, which raises.
    """
    try:
        return parse_json_object(raw)
    except ModelResponseError:
        return {}


def extract_fields(doc_id: int) -> dict:
    """Extract the configured fields for one document, replacing any earlier run.

    Raises DocumentNotFoundError or DocumentNotClassifiedError before doing any
    work, since which fields to ask for depends on the document type. Raises
    ModelResponseError (from the live path) before anything is written.
    """
    rows = db.query(
        "SELECT id, doc_type, content FROM document WHERE id = %s", (doc_id,)
    )
    if not rows:
        raise DocumentNotFoundError(doc_id)

    doc = rows[0]
    if not doc["doc_type"]:
        raise DocumentNotClassifiedError(doc_id)

    if USE_LIVE_MODEL:
        fields = _extract_with_model(doc)
    else:
        fields = offline.extract(doc["doc_type"], doc["content"])

    _replace_extractions(doc_id, fields)
    return fields


def _replace_extractions(doc_id: int, fields: dict) -> None:
    """Swap a document's stored fields for the new ones atomically.

    One session connection, one transaction: readers see either the old run or
    the new one, never a mix or an empty gap.
    """
    with db.session() as conn, conn.transaction():
        db.execute("DELETE FROM extraction WHERE document_id = %s", (doc_id,), conn=conn)
        for name, value in fields.items():
            db.execute(
                """INSERT INTO extraction (document_id, field_name, field_value)
                        VALUES (%s, %s, %s)""",
                (doc_id, name, None if value is None else str(value)),
                conn=conn,
            )


def _extract_with_model(doc: dict) -> dict:
    """Ask the model for the fields configured for this document type.

    Raises ModelResponseError if the reply holds no JSON object, so that a
    failed extraction is never mistaken for an empty one.
    """
    prompt = build_extraction_prompt(doc["doc_type"], doc["content"])

    response = _client.messages.create(
        model=CLASSIFIER_MODEL,
        max_tokens=512,
        messages=[{"role": "user", "content": prompt}],
    )

    return parse_json_object(response.content[0].text)
