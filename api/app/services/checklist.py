"""
Checklist verdicts for a loan file.

Pure logic: takes the file's product, the required document types for that
product, and the file's documents. Knows nothing about the database.
"""

from enum import Enum


class Status(str, Enum):
    COMPLETE = "complete"
    INCOMPLETE = "incomplete"
    CANNOT_EVALUATE = "cannot_evaluate"


class Reason(str, Enum):
    PRODUCT_UNKNOWN = "product_unknown"
    UNCLASSIFIED_DOCUMENTS = "unclassified_documents"
    REQUIRED_DOCUMENTS_MISSING = "required_documents_missing"


def evaluate(product: str | None, required_types: list[str], documents: list[dict]) -> dict:
    """Decide whether a file is complete, incomplete, or cannot be evaluated.

    `documents` are dicts with `id` and `doc_type`; a None doc_type means the
    document has not been classified. A file with unclassified documents is
    never reported as complete, because any of them might be a required type.

    An unknown product is one that is None or has no required types on record:
    there is nothing to check the file against.
    """
    unclassified_ids = [d["id"] for d in documents if d["doc_type"] is None]
    unclassified_reasons = [Reason.UNCLASSIFIED_DOCUMENTS] if unclassified_ids else []

    if product is None or not required_types:
        return _verdict(
            Status.CANNOT_EVALUATE, [], [Reason.PRODUCT_UNKNOWN] + unclassified_reasons, unclassified_ids
        )

    present_types = {d["doc_type"] for d in documents if d["doc_type"] is not None}
    missing = [t for t in required_types if t not in present_types]

    if missing:
        return _verdict(
            Status.INCOMPLETE, missing, [Reason.REQUIRED_DOCUMENTS_MISSING] + unclassified_reasons, unclassified_ids
        )
    if unclassified_ids:
        return _verdict(Status.CANNOT_EVALUATE, [], unclassified_reasons, unclassified_ids)
    return _verdict(Status.COMPLETE, [], [], [])


def _verdict(status: Status, missing: list[str], reasons: list[Reason], unclassified_ids: list[int]) -> dict:
    return {
        "status": status.value,
        "missing": missing,
        "reasons": [reason.value for reason in reasons],
        "unclassified_document_ids": unclassified_ids,
    }
