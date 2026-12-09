"""
Document classification service.

Decides which of the known document types an uploaded file is, and writes the
answer back to the document row along with a confidence.

Two paths. The offline classifier in app/services/offline.py runs by default
and needs no credentials. When ANTHROPIC_API_KEY is set, the live path sends
the document text to the model instead.
"""

import logging

import anthropic

from app.config import (
    ANTHROPIC_API_KEY,
    CLASSIFIER_MODEL,
    CONFIDENCE_THRESHOLD,
    USE_LIVE_MODEL,
)
from app.prompts import DOC_TYPES, build_classification_prompt
from app.services import offline
from app.utils.confidence import parse_confidence
from app.services.model_json import ModelResponseError, parse_json_object
from app import db

logger = logging.getLogger(__name__)

# The client is constructed once at import time and reused for every call.
client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY) if USE_LIVE_MODEL else None


def classify_document(doc_id: int, conn=None) -> dict | None:
    """Classify a single document and persist the result.

    Args:
        doc_id: the primary key of the document to classify.
        conn: an optional connection from db.session() to reuse. When omitted,
            each statement opens and commits on its own connection.

    Returns:
        A dict with doc_type and confidence, or None if classification failed.
    """
    rows = db.query(
        "SELECT id, filename, content FROM document WHERE id = %s",
        (doc_id,),
        conn=conn,
    )
    if not rows:
        logger.warning("Document %s not found", doc_id)
        return None

    doc = rows[0]

    if USE_LIVE_MODEL:
        result = _classify_with_model(doc)
    else:
        doc_type, confidence = offline.classify(doc["content"])
        result = {"doc_type": doc_type, "confidence": confidence}

    if result is None:
        return None

    db.execute(
        """UPDATE document
              SET doc_type = %s, confidence = %s, classified_at = now()
            WHERE id = %s""",
        (result["doc_type"], str(result["confidence"]), doc_id),
        conn=conn,
    )
    return result


def _classify_with_model(doc: dict) -> dict | None:
    """Ask the model to classify one document.

    Returns None when the call, the parse or the validation fails, in which case
    the document is left unclassified and can be retried later.
    """
    prompt = build_classification_prompt(doc["filename"], doc["content"])

    try:
        response = client.messages.create(
            model=CLASSIFIER_MODEL,
            max_tokens=256,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text
    except Exception as e:
        logger.error("Classification call failed for document %s: %s", doc["id"], e)
        return None

    try:
        parsed = parse_json_object(text)
    except ModelResponseError as e:
        logger.error(
            "Could not parse model response for document %s: %s", doc["id"], e
        )
        return None

    result = _validate_classification(parsed)
    if result is None:
        logger.error("Model returned an invalid classification for document %s", doc["id"])
    return result


def _validate_classification(parsed: dict) -> dict | None:
    """Return a checked doc_type and confidence, or None if either is unusable.

    Confidence may arrive as a numeric string, so it is coerced to a float first.
    """
    doc_type = parsed.get("doc_type")
    if doc_type not in DOC_TYPES:
        return None

    raw_confidence = parsed.get("confidence")
    if isinstance(raw_confidence, bool):
        return None
    try:
        confidence = float(raw_confidence)
    except (TypeError, ValueError):
        return None
    if not 0.0 <= confidence <= 1.0:
        return None

    return {"doc_type": doc_type, "confidence": confidence}


def classify_pending(limit: int = 50) -> list[dict]:
    """Classify every document that has not yet been classified.

    Uses one db.session() connection for the whole run instead of two per
    document. The session autocommits, so each document's UPDATE is saved as soon
    as it runs and no transaction is held open during a model call. A database
    error on one document is logged and skipped; the run only stops if the
    connection itself is lost. Returns the successful results.
    """
    results = []
    with db.session() as conn:
        pending = db.query(
            "SELECT id FROM document WHERE doc_type IS NULL ORDER BY id LIMIT %s",
            (limit,),
            conn=conn,
        )
        for row in pending:
            result = _classify_isolated(row["id"], conn)
            if result is not None:
                results.append(result)

    return results


def _classify_isolated(doc_id: int, conn) -> dict | None:
    """Classify one document, containing database errors to that document."""
    try:
        return classify_document(doc_id, conn=conn)
    except db.DatabaseError:
        if conn.closed:
            raise
        logger.exception("Classification failed for document %s; continuing", doc_id)
        return None


def needs_review(confidence) -> bool:
    """Return True if a classification should be queued for human review.

    Accepts a stored value ("0.94", "88%", None) or a number. A classification
    is accepted automatically only when its confidence can be read and is above
    the configured threshold. At or below it, or unreadable, a human reviews it.
    """
    value = parse_confidence(confidence)
    if value is None:
        return True
    return value <= CONFIDENCE_THRESHOLD


def with_review_flag(doc: dict) -> dict:
    """Add needs_review to a document row, in place, and return it.

    Only classified documents can need review; an unclassified document needs
    classifying first, which the UI already shows separately.
    """
    doc["needs_review"] = doc.get("doc_type") is not None and needs_review(doc.get("confidence"))
    return doc
