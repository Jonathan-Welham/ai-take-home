# API-01: Missing-documents report says a file is complete when it isn't

## Problem

`GET /loans/{id}/missing` returned `"missing": []` for `LF-10027` (Augustin
Delacroix). The file has two documents:

- `file1.pdf`, classified as `pay_stub`
- `file2.pdf`, a servicer form letter with `doc_type` NULL (unclassified)

The file is not complete under any definition. The report said it was, and the
API response gave no way to tell "passes" apart from "cannot be evaluated".

Seed reference: `LF-10027` is `loan_file` id 7 in `db/02_seed.sql` (line 28 for
the loan row, lines 69-70 for its documents). Its `product` is NULL.

## Root causes

The original logic lived in `api/app/routes/loans.py` (before this change):

1. **Null product produces an empty checklist.** The checklist query
   (`loans.py:53-56`) runs `WHERE product = %s` with a NULL parameter. In SQL,
   `product = NULL` is never true, so the query returns no rows. An empty
   checklist means nothing is required, so `missing` is vacuously `[]`.
2. **Unclassified documents are ignored.** The presence query
   (`loans.py:57-60`) uses `SELECT DISTINCT doc_type`, which returns a NULL row
   for unclassified documents. That NULL goes into `present_types`
   (`loans.py:62`) and matches nothing. The response never mentions the
   unclassified document, so a file with one has no way to say "not evaluated".
3. **The response has no verdict.** The response (`loans.py:65-70`) carries only
   `missing`. A caller cannot distinguish a file that passes from one that could
   not be checked.

## Product decision

When a file's product is unknown (NULL, or a product with no checklist on
record), the API does not report the file as complete or incomplete. It reports
`cannot_evaluate`, with `missing: []` because the missing list cannot be
computed. Reason: "nothing missing" is a claim about the file, and with no
checklist we have no basis for that claim. Reporting `complete` would send the
file on to underwriting. Reporting `incomplete` with a made-up list would be
equally wrong.

Unclassified documents follow the same logic. An unclassified document might be
a required type, so the file is never `complete` while one exists:

- Required types missing: `incomplete`. The missing list is still accurate,
  because a missing required type is missing whatever the unclassified document
  turns out to be.
- Nothing required missing, but unclassified documents exist: `cannot_evaluate`.

## Response contract

`GET /loans/{id}/missing`. Example for LF-10027 (the unclassified document ID
is illustrative):

```json
{
  "loan_file_id": 7,
  "reference": "LF-10027",
  "product": null,
  "status": "cannot_evaluate",
  "missing": [],
  "reasons": ["product_unknown", "unclassified_documents"],
  "unclassified_document_ids": [8]
}
```

- `loan_file_id`, `reference`, `product`, `missing`: unchanged from before.
- `status`: one of `complete`, `incomplete`, `cannot_evaluate`.
- `reasons`: zero or more of `product_unknown`, `unclassified_documents`,
  `required_documents_missing`. All applicable reasons are listed.
- `unclassified_document_ids`: IDs of documents with NULL `doc_type`. Always
  present, empty when there are none.

Status rules (implemented in `api/app/services/checklist.py`):

| Condition | status | reasons |
|---|---|---|
| Product NULL or no checklist | `cannot_evaluate` | `product_unknown` (+ `unclassified_documents` if any) |
| Required type missing | `incomplete` | `required_documents_missing` (+ `unclassified_documents` if any) |
| Nothing missing, unclassified documents exist | `cannot_evaluate` | `unclassified_documents` |
| Nothing missing, all classified | `complete` | `[]` |

Routing and data access: `loans.py` fetches the loan row, fetches documents as
`id, doc_type` (no `DISTINCT`), skips the checklist query when product is NULL,
and passes the rows to the pure `checklist.evaluate()`.

## UI guidance (follow-up, out of scope for this branch)

`web/src/components/DocumentList.tsx` currently shows the missing list only when
`missing.missing.length > 0`. That hides every non-complete state except one.
The UI should render by `status`:

- `complete`: a positive indicator such as "All required documents present".
- `incomplete`: list `missing` as today. If `unclassified_document_ids` is
  non-empty, add a note that some documents still need classifying.
- `cannot_evaluate` with `product_unknown`: "Cannot check this file: product
  not set." Link to the loan's product field so a reviewer can set it.
- `cannot_evaluate` with `unclassified_documents`: "Cannot confirm this file is
  complete: N document(s) need classifying." Highlight the documents named by
  `unclassified_document_ids`.

Never render `cannot_evaluate` as "no missing documents". The `missing` array is
empty in that state, so an empty-list check alone will show the wrong thing.

The `Missing` type in `web/src/lib/api.ts` needs the new fields.

## Tests

- `api/tests/test_checklist.py`: pure unit tests, one or more per verdict,
  including the exact LF-10027 shape and the "unclassified never complete" rule.
- `api/tests/test_missing_route.py`: `TestClient` with `app.db.query`
  monkeypatched. Reproduces LF-10027 and asserts `status == "cannot_evaluate"`,
  `reasons == ["product_unknown", "unclassified_documents"]`, and that the
  checklist query is never issued. No database access.

Test run (`docker compose exec -T -w /tmp/API-01 api pytest -q -p no:cacheprovider`):

```
27 passed, 1 warning in 0.38s
```

The 27 are the 13 existing tests plus 14 new (9 unit, 5 route). The warning is a
DeprecationWarning from starlette's TestClient, not from this change.
