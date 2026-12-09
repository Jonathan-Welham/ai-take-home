# PERF-01: 42 documents, 85 database connections

## The arithmetic

`classify_pending` runs one `SELECT` for the pending list, then for each document
one `SELECT` (in `classify_document`) and one `UPDATE` (via `db.execute`). Each of
those opened its own connection in `app/db.py`:

    1 + 42 × 2 = 85 connections per click

Before this change, each call was a separate connection, opened and closed in turn.

## Does it matter?

**Not for connection limits.** The work is strictly sequential, so peak concurrency
from one click is 1 connection. The API routes are plain `def` functions, so FastAPI
runs them in its threadpool (default 40 threads). Postgres `max_connections` is 100
(checked with `show max_connections`). Reaching 100 would take roughly 100
classify requests running at the same moment, far beyond what this app sees.

**It does matter for latency**, and the cost scales with the number of connections,
not with the document count alone. Measured locally (`api/scripts/bench_connections.py`,
median of 5 runs, read-only `SELECT 1`):

| Measurement | Result |
|---|---|
| 85 × (connect + SELECT + close) | 319.3 ms |
| 85 × SELECT on one shared connection | 8.5 ms |
| Cost per connect + close (derived) | ≈ 3.66 ms |
| Cost per statement on a shared connection (derived) | ≈ 0.10 ms |

Locally, connection setup is about 311 ms of each click (85 × 3.66 ms). That is
tolerable. The database here is a sidecar on the same Docker network. A remote
or TLS-protected database costs more per connect. The 20–50 ms range below is an
assumption, not a measurement.

| Per-connect cost | Connect overhead per click (42 docs) | Documents per click before overhead reaches 1 s |
|---|---|---|
| 3.66 ms (measured, local) | ≈ 0.31 s | ≈ 137 |
| 20 ms (assumed, remote) | ≈ 1.7 s | ≈ 25 |
| 50 ms (assumed, remote + TLS) | ≈ 4.25 s | ≈ 10 |

The threshold is 1 s of connection overhead per click, which is a judgment call. The
"documents" column assumes 2 connections per document. Each document costs
2 × per-connect cost.

**Conclusion:** at 42 documents on the local database, this is fine. On a remote
database it is not: the click would spend 1.7–4.25 s just opening connections. The
cutoff is about 10–25 documents per click for a remote database, or about 137 locally.

## Live model

With the live model at about 1 s per document, a 42-document click takes about 42 s.
Connection overhead is 0.3 s locally (under 1%) and 1.7–4.25 s remotely (4–10%).
Connection cost is noise next to the model call. Model latency would dominate the
optimisation budget.

## What changed

- `app/db.py`: `session()` yields one connection that commits on success and rolls
  back on exception. `query()` and `execute()` take an optional `conn=`. Without it
  they behave as before.
- `app/services/classifier.py`: `classify_document(doc_id, conn=None)` passes `conn`
  through. `classify_pending` opens one session and commits after each document.

### Transaction granularity

Each document is committed separately, not the whole batch in one transaction:

- **Failure isolation.** If one document raises, only its uncommitted write is lost.
  Documents already classified stay saved.
- **Lock duration.** Each `UPDATE` holds its row lock only until that document's
  commit. One batch transaction would hold locks on every classified row for the
  whole batch. With the live model that is about 42 s, during which a reviewer
  editing one of those rows would be blocked.
- **Atomicity per document.** The `SELECT` and the `UPDATE` for one document now
  share a transaction. Before, they were on different connections.

A trade-off: with the live model, the `SELECT` opens a transaction that stays idle
for the duration of the model call (about 1 s). A plain `SELECT` takes no row locks,
so this does not block anything. It is an accepted cost.

## Before and after

| Metric | Before | After |
|---|---|---|
| Connections per click (42 docs) | 85 (1 + 2 × 42) | 1 |
| Connection setup cost, local (measured per connect) | ≈ 311 ms | ≈ 4 ms (one connect) |
| Connection setup cost, remote at 20 ms (assumed) | ≈ 1.7 s | ≈ 20 ms |
| Connection setup cost, remote at 50 ms (assumed) | ≈ 4.25 s | ≈ 50 ms |
| Statements per click | 85 | 85 (same) |
| Commits per click | 42 | 42 (same granularity) |
| Read and write for one document | Separate connections | One transaction |

The connection count is verified by `api/tests/test_db_connections.py`, which uses a
counting fake for `psycopg.connect`: 2 × 42 for per-document calls, 1 for
`classify_pending`. The "after" latency figures are derived from the local
measurement, not timed end to end. Timing the real classify path would mean writing
to the live database, which this ticket does not allow.

## Why not `psycopg_pool`

- It is a new dependency. The API image would need a rebuild, and the requirements
  file would change.
- A pool needs sizing (min/max size, timeouts, idle eviction, and how it interacts
  with the 40-thread FastAPI pool). That is operational work with nothing to show
  for it at one request at a time.

Revisit a pool when:

- many classify requests run concurrently, or the API runs as several processes;
- the database is remote, so the per-connect cost is large;
- connection setup shows up in profiles of other endpoints.

Opening one connection per unit of work is enough for the current workload.
