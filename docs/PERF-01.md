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

## What changed (option B: connection-scoped unit of work)

```
before:  classify_pending ─▶ query() ─▶ connect ┐
                             per doc: query()  ─▶ connect ├─ 85 connections
                                      execute()─▶ connect ┘

after:   classify_pending ─▶ with db.session() as conn   (1 autocommit connection)
                               ├─ query(…, conn=conn)          pending list
                               └─ per doc, isolated:
                                    query(…, conn=conn)        read document
                                    classify (offline or model) no transaction open
                                    execute(…, conn=conn)      UPDATE, commits itself
                                    db.DatabaseError → log, skip doc, continue
                                    connection lost  → stop the batch
```

- `app/db.py`: `session()` yields one **autocommit** connection. `query()` and
  `execute()` take an optional `conn=`; without it they behave exactly as before.
  `DatabaseError` re-exports `psycopg.Error` so services don't import the driver.
  Callers needing several statements to commit together use
  `with conn.transaction():` on the session connection (UI-02 uses this).
- `app/services/classifier.py`: `classify_document(doc_id, conn=None)` passes
  `conn` through. `classify_pending` opens one session and runs each document
  through `_classify_isolated`.

### Why autocommit, not one transaction per document

The first version shared one connection but left a transaction open from each
document's `SELECT` to its commit. Two problems came up in review:

- **Idle transaction during the model call.** On the live path, every document held
  an open transaction for the ~1 s model call. Autocommit means the `SELECT` commits
  immediately; nothing is open while waiting on the model.
- **One failure stopped the batch.** There was no per-document error handling, and a
  failed statement aborts the open transaction. Now each document is isolated: a
  `DatabaseError` is logged and the batch moves on, and with autocommit a failed
  statement leaves the connection usable. If the connection itself is lost
  (`conn.closed`), the batch stops rather than logging 40 identical failures.

Read and write for one document are not atomic, and do not need to be: the model
call sits between them, so holding a transaction across them would only reintroduce
the idle-transaction problem. The `UPDATE` is a single statement and is atomic on
its own.

## Before and after

| Metric | Before | After |
|---|---|---|
| Connections per click (42 docs) | 85 (1 + 2 × 42) | 1 |
| Connection setup cost, local (measured per connect) | ≈ 311 ms | ≈ 4 ms (one connect) |
| Connection setup cost, remote at 20 ms (assumed) | ≈ 1.7 s | ≈ 20 ms |
| Connection setup cost, remote at 50 ms (assumed) | ≈ 4.25 s | ≈ 50 ms |
| Statements per click | 85 | 85 (same) |
| Commits per click | 42 | 42 (one per UPDATE, autocommit) |
| Transaction open during model call | No | No |
| One document fails | Batch stops | Logged, batch continues |

`api/tests/test_db_connections.py` uses a counting fake for `psycopg.connect` and
checks:

- 2 × 42 connections for per-document calls, 1 for `classify_pending`;
- the session connection is opened with `autocommit=True`;
- one failing document is skipped and the other 41 are classified;
- a lost connection stops the batch.

Full suite: `78 passed` (`docker compose exec api pytest`, run against a copy of
this branch). The "after" latency figures are derived from the local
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
