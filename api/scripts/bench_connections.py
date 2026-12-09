"""Measure the cost of opening database connections, read-only.

Compares 85 statements, each on a freshly opened connection, against the same
85 statements on one shared connection. Only SELECT 1 is issued, so nothing in
the database changes. The connection string is read from app.config and is not
printed.

Run from the api directory inside the container:
    python scripts/bench_connections.py
"""

import statistics
import sys
import time
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import DATABASE_URL

STATEMENTS = 85
REPEATS = 5


def connect_per_statement() -> float:
    start = time.perf_counter()
    for _ in range(STATEMENTS):
        with psycopg.connect(DATABASE_URL) as conn:
            conn.execute("SELECT 1").fetchone()
    return (time.perf_counter() - start) * 1000


def one_shared_connection() -> float:
    start = time.perf_counter()
    with psycopg.connect(DATABASE_URL) as conn:
        for _ in range(STATEMENTS):
            conn.execute("SELECT 1").fetchone()
    return (time.perf_counter() - start) * 1000


def main() -> None:
    per_statement_ms = [connect_per_statement() for _ in range(REPEATS)]
    shared_ms = [one_shared_connection() for _ in range(REPEATS)]

    per_statement_median = statistics.median(per_statement_ms)
    shared_median = statistics.median(shared_ms)
    overhead_per_connect = (per_statement_median - shared_median) / STATEMENTS

    print(f"statements per run: {STATEMENTS}, repeats: {REPEATS} (median reported)")
    print(f"connect per statement: {STATEMENTS} connections, {per_statement_median:.1f} ms total")
    print(f"one shared connection: 1 connection, {shared_median:.1f} ms total")
    print(f"approx. cost per connect+close: {overhead_per_connect:.2f} ms")


if __name__ == "__main__":
    main()
