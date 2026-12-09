"""Duplicate detection for the documents on one loan file.

A duplicate here means: same loan file, and the extracted text is identical
once case and whitespace are ignored. Filenames are ignored on purpose, since
browsers rename retried uploads and resubmissions get new names.

This module is pure. Callers load the documents and pass them in, and nothing
is ever deleted or changed. See notes/DATA-02.md for why fuzzy matching and
cross-loan-file matching are out of scope.
"""

import hashlib

IDENTICAL_CONTENT = "identical_content"


def normalize(content: str) -> str:
    """Case-fold the text and collapse every run of whitespace to one space."""
    return " ".join(content.split()).casefold()


def fingerprint(content: str) -> str:
    """Return a stable sha256 hex digest of the normalized text."""
    return hashlib.sha256(normalize(content).encode("utf-8")).hexdigest()


def find_duplicates(documents: list[dict]) -> list[dict]:
    """Group documents whose content is identical.

    Each document needs id, filename, content and uploaded_at. Only groups of
    two or more are returned. The canonical document is the earliest upload,
    with the lowest id breaking ties; the rest are duplicates of it.
    """
    by_fingerprint: dict[str, list[dict]] = {}
    for document in documents:
        by_fingerprint.setdefault(fingerprint(document["content"]), []).append(document)

    return [
        _describe_group(sorted(members, key=_precedence))
        for members in by_fingerprint.values()
        if len(members) > 1
    ]


def _precedence(document: dict) -> tuple:
    return (document["uploaded_at"], document["id"])


def _describe_group(members: list[dict]) -> dict:
    canonical, *duplicates = members
    return {
        "canonical_id": canonical["id"],
        "duplicate_ids": [document["id"] for document in duplicates],
        "filenames": [document["filename"] for document in members],
        "reason": IDENTICAL_CONTENT,
    }
