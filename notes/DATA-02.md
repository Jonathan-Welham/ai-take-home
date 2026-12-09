# DATA-02: Duplicate documents on a loan file

## Definition of a duplicate

Two documents are duplicates when both hold:

1. They belong to the same loan file.
2. Their extracted text is identical after normalization: case is folded and every run of whitespace is collapsed to one space. Filenames are not part of the comparison.

This is the "exact" tier. It is the only tier implemented.

Tiers that are not duplicates:

- **Same employer and amounts, different distinguishing field.** `LF-10025` has `stub1.pdf` (Pay date 08/07/2026) and `stub2.pdf` (Pay date 07/24/2026). The employer, gross and net match, but these are two consecutive legitimate pay stubs. The pay date is a distinguishing field, so the texts differ and no group is formed.
- **Same content on different loan files.** Out of scope for this ticket. See "Cross-file identical content" below.

## Assumptions

- `document.content` is the text a PDF extractor produced. No binaries are stored, so byte-level comparison is not available and the text is the best identity signal.
- Extraction is deterministic for the same file. If the same PDF extracts with different whitespace or casing, normalization absorbs that.
- Filenames carry no identity. Browsers rename retried uploads (`upload (1).pdf`), and resubmissions arrive under new names (`first_meridian_july.pdf`).
- The audit trail matters. Documents are never deleted or hidden by this feature, so a flagged duplicate can always be inspected.
- A duplicate is a duplicate because its text is identical. It does not mean the borrower acted in bad faith. A retried upload and a deliberate resubmission look the same to the system.

## Canonical document

Within a group, the canonical document is the earliest `uploaded_at`. Ties go to the lowest `id`. The canonical document is the one that would be kept if a later step collapses the group.

For `LF-10021`, `scan_0002.pdf` (uploaded 2026-08-03) is canonical and `first_meridian_july.pdf` (uploaded 2026-08-09) is its duplicate.

## Options considered

### A. Detect on read (chosen)

`GET /loans/{loan_id}/duplicates` computes groups from stored content each time it is called. The module is pure and the route is read-only.

- Pros: no schema change, no migration, works against existing data (the seed already contains the duplicates), trivially reversible, and easy to test.
- Cons: recomputed per request. Fine at the current volume (a loan file has a handful of documents). Nothing prevents a duplicate from being uploaded again; this only reports them.

### B. Content hash column plus a uniqueness constraint

Add `content_hash` to `document`, populate it on insert, and add `UNIQUE (loan_file_id, content_hash)` so an upload of identical content is refused.

- Pros: prevents the duplicate instead of reporting it. Lookups are indexed.
- Cons: needs a schema change, which is owned by the migration owner and is not part of this ticket. There is no upload endpoint that could enforce it yet, so there is nothing to refuse at. A hard refusal also blocks a legitimate re-upload, such as a corrected statement whose extracted text happens to match. Revisit this once an upload endpoint and a migration owner exist. The option is still valid then, and the normalization in `duplicates.normalize` must be reused so both paths agree.

### C. Fuzzy matching

Use similarity scoring (edit distance, token overlap, shingling) to catch near-duplicates such as scans with different OCR noise.

Rejected for now:

- It would flag `LF-10025`. The two pay stubs differ by a single date line, so any similarity score will rate them as near-identical, and that closeness is exactly what makes them legitimate. A threshold that catches OCR noise also catches consecutive pay stubs.
- Any fuzzy result needs a human to decide. That means a review queue, and no queue exists.
- The brief asks for a decision rule, and a similarity threshold is a tuning knob with no principled value. Exact matching has a defined answer for every input.

### D. Cross-file matching

Flag identical content appearing on different loan files.

Rejected for this feature. Identical content across files is a different signal: it can indicate fraud (one document reused across applications) or a mis-filing (a document attached to the wrong borrower). Those cases belong to a fraud or intake-QA owner who can act on them. Mixing them into per-file duplicate detection would produce false alarms on shared documents such as a common lender statement.

## What the UI should do

- **Flag on the document.** Show "Duplicate of `<canonical filename>`" on each duplicate. The canonical document is shown without a flag.
- **Collapse in the list.** In the document list for a loan file, show one row per group with a count ("3 copies"), and expand to reveal the duplicates. Do not hide them outright.
- **Keep them accessible.** Duplicates stay visible on expand and stay linked from the canonical row, so an analyst can always see the full set.
- **Do not auto-delete or auto-merge.** These are actions for a person, and the audit trail depends on them remaining in place.

## Route contract

`GET /loans/{loan_id}/duplicates`

```json
{
  "loan_file_id": 11,
  "reference": "LF-10031",
  "duplicate_groups": [
    {
      "canonical_id": 37,
      "duplicate_ids": [38, 39],
      "filenames": ["upload.pdf", "upload (1).pdf", "upload (2).pdf"],
      "reason": "identical_content"
    }
  ]
}
```

- `filenames` lists every member of the group in the same order as `[canonical_id, *duplicate_ids]`.
- `reason` is always `identical_content` for now. It is included so future tiers can be added without changing the shape.
- Returns 404 when the loan file does not exist. The `/missing` endpoint is unchanged.

## Test evidence

Unit and route tests are in `api/tests/test_duplicates.py`. They use the seed strings verbatim and do not touch the database. The route tests monkeypatch `app.db.query`.

Run result:

```
23 passed, 1 warning in 0.37s
```

That is the 13 existing tests plus 10 new ones. The warning comes from Starlette's `TestClient` and is not from this change.
