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
    """Extract the configured fields for one document.

    Skips documents that have not been classified yet, since which fields to
    ask for depends on the document type.
    """
    rows = db.query(
        "SELECT id, doc_type, content FROM document WHERE id = %s", (doc_id,)
    )
    if not rows:
        return {}

    doc = rows[0]
    if not doc["doc_type"]:
        logger.info("Document %s is not classified yet, skipping extraction", doc_id)
        return {}

    if USE_LIVE_MODEL:
        fields = _extract_with_model(doc)
    else:
        fields = offline.extract(doc["doc_type"], doc["content"])

    for name, value in fields.items():
        db.execute(
            """INSERT INTO extraction (document_id, field_name, field_value)
                    VALUES (%s, %s, %s)""",
            (doc_id, name, None if value is None else str(value)),
        )

    return fields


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
