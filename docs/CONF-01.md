# CONF-01: `needs_review()` compared a number to a string

## Problem

```
config.py          CONFIDENCE_THRESHOLD = os.environ.get(..., "0.75")   ← a str
classifier.py      return confidence <= CONFIDENCE_THRESHOLD

  0.94   <= "0.75"  → TypeError                    (float from the classifier)
  "0.94" <= "0.75"  → text comparison, not numeric (value read back from the DB)
  "88%"  <= "0.75"  → False, but 0.88 vs 0.75 is the real question
```

Nothing called `needs_review()` yet, so nothing was visibly broken, but the
first caller would get a crash or wrong review decisions. Separately, the UI
had its own threshold (`< 0.75`) while the API used `<= 0.75`, so the two
disagreed at exactly 0.75.

## Fix

```
config.py ─────────▶ CONFIDENCE_THRESHOLD: float
                     invalid env value → logger.exception(...) + default 0.75
                     (the app keeps running)
                            │
utils/confidence.py ─▶ parse_confidence(raw) -> float | None
                     "0.94" | ".9" | "88%" | 0.94 → fraction;  NULL | "abc" | "94" | "1.5" → None
                     same rules as web/src/utils/normalize.ts
                            │
classifier.needs_review(raw) -> bool
                     unreadable → True (a human reviews it)
                     else value <= CONFIDENCE_THRESHOLD
                            │
classifier.with_review_flag(doc) ─▶ GET /loans/{id}, GET /documents, GET /documents/{id}
                     every document row carries needs_review
                     (unclassified documents are False: they need classifying, not reviewing)
                            │
web: <ReviewFlag needsReview={doc.needs_review} />  "Needs review" pill
     the UI's own LOW_CONFIDENCE_THRESHOLD and isLow are removed
```

### Decisions

- **Bad threshold does not stop the app.** An invalid `CONFIDENCE_THRESHOLD`
  (not a number, outside 0–1, NaN) is logged with `logger.exception` and the
  default 0.75 is used. A missing value uses the default silently.
- **Fail safe.** A classified document whose confidence cannot be read is sent
  to review, never auto-accepted.
- **One source of truth.** The API owns the threshold and the boundary rule
  (at or below = review). The UI only displays `needs_review`, so changing the
  threshold in config changes the UI too.
- **Bare integers are rejected.** `"94"` could mean 94% or a broken fraction;
  guessing is worse than flagging it for review.

### Not done (by request)

Converting `document.confidence` to a numeric column, backfilling `"88%"`
values and adding a 0–1 check constraint. That needs a database owner; parsing
on read keeps behaviour correct until then.

## Tests

- `api/tests/test_config.py`: valid, missing and invalid thresholds; a bad
  environment value on import logs an error and keeps the default.
- `api/tests/test_confidence.py`: every seed format plus edge and garbage cases.
- `api/tests/test_classifier.py`: above, at (0.75), below, unreadable, and the
  float-from-classifier regression.
- `api/tests/test_review_flag.py`: the flag on `GET /loans/{id}` and
  `GET /documents`, and unclassified documents are not flagged.
- Web: `tsc --noEmit` clean, `npm run test:unit` 25/25.
- Full API suite: `141 passed`.
