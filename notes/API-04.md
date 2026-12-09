# API-04: Classification fails when the model wraps its answer in a code fence

## Root cause

Both live model paths parsed the reply with a bare `json.loads(text)`. That only
succeeds when the whole reply is a JSON object. Models frequently return the
object inside a Markdown fence (```` ```json ... ``` ````) or put a sentence of
preamble before it, so the parse raised.

The two services then failed differently:

- `classifier._classify_with_model` caught the error, logged it and returned
  `None`. The document stayed unclassified and the route returned 502.
- `extractor.parse_model_json` caught the error and returned `{}`.
  `extract_fields` then wrote zero rows and the route returned `200 {}`. That is
  indistinguishable from "the document has no extractable fields", so the
  failure was silent data loss.

## Parse strategy

`app/services/model_json.py` is now the single owner of parsing model JSON.
`parse_json_object(raw)` tries, in order:

1. Strict `json.loads` on the stripped reply.
2. The contents of the first fenced block (```` ```json ```` or bare ```` ``` ````,
   tag matched case-insensitively).
3. Each `{` in the reply as the start of an object, via
   `json.JSONDecoder().raw_decode`, returning the first object that decodes.

A reply that decodes to a non-object (array, number, `null`) is an error, not a
fallback. Failure raises `ModelResponseError(ValueError)` with a fixed message
that never echoes the reply, so it is safe to log.

Why this order:

- Strict parse first keeps the common, well-formed case exact and cheap.
- The fence step comes before the scan so that a stray `{...}` in the preamble
  (for example an example format quoted in prose) cannot beat the object the
  model actually fenced.
- `raw_decode` from each `{` handles braces inside string values and trailing
  prose correctly, where a regex over `{...}` does not.

Alternatives considered:

- **Regex only** (extract `{...}` with a greedy or non-greedy pattern). Breaks on
  nested objects and on braces inside string values, and needs a second pass to
  find the right one. The scan with `raw_decode` gets the JSON grammar right
  without re-implementing it.
- **Tool use / structured output** (define the classification as a tool with an
  input schema, or use the API's structured output mode). This is the better
  long-term fix: the API enforces the shape and the fence problem disappears.
  It was not done here because it changes the request contract and the prompt,
  needs a live model to verify, and the ticket asks for a robust parse that can
  be proven without an API key. The parser stays useful as a fallback either
  way, since the reply is still text when the call returns.

## Failure semantics: extractor vs classifier

The ticket asked whether the difference in failure handling was deliberate. It
was not. Nothing in the code or the prompt suggests an empty result is the
intended answer to an unparseable reply. The decision made:

- Parse failure is an operational error, not a valid empty result. The extractor
  now raises `ModelResponseError`, and `POST /documents/{id}/extract` returns
  `502 {"detail": "extraction failed"}`. The parse happens before any insert, so a
  failed extraction writes no rows and can be retried.
- The classifier keeps its existing contract (`None` → 502, document left
  unclassified) and additionally rejects replies that parse but are invalid:
  `doc_type` must be in `prompts.DOC_TYPES`, and `confidence` must coerce to a
  float in `[0, 1]`. Numeric strings such as `"0.9"` are accepted. Booleans are
  rejected even though Python would coerce them.
- `extractor.parse_model_json` is kept as a thin legacy wrapper that returns `{}`
  on failure, so existing callers and `test_extractor.py` keep working. Nothing
  in the extraction path uses it. It is documented as legacy because it cannot
  distinguish "no fields" from "unparseable".

Not changed, and worth a follow-up ticket: `extract_fields` still returns `{}`
with 200 when the document does not exist or is not yet classified. Those are
also indistinguishable from "no fields found" at the route level.

## Files

- `api/app/services/model_json.py` (new): `ModelResponseError`, `parse_json_object`.
- `api/app/services/classifier.py`: uses `parse_json_object`;
  `_validate_classification` added.
- `api/app/services/extractor.py`: `_extract_with_model` raises on parse failure;
  `parse_model_json` reduced to a legacy wrapper.
- `api/app/routes/documents.py`: `/extract` maps `ModelResponseError` to 502.
- `api/tests/test_model_json.py` (new), `api/tests/test_classifier.py`,
  `api/tests/test_extractor.py`, `api/tests/test_documents_routes.py` (new).

## Test evidence

No DB or network is touched. The classifier and extractor tests replace
`client` / `_client` with a fake whose `messages.create` returns an object with
`.content[0].text`. The route tests replace `extractor.extract_fields`.

```
$ docker compose exec -T -w /tmp/API-04 api pytest -q -p no:cacheprovider
.................................................                        [100%]
49 passed in 0.41s
```
