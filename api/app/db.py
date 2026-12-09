"""Database access helpers.

Thin wrapper over psycopg. Each standalone query() or execute() opens its own
connection, which is cheap at the volumes here. Code that issues many statements
in a row can use session() to share one connection instead.
"""

from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from app.config import DATABASE_URL


def connect(**options):
    """Open a new database connection with dict-style rows."""
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, **options)


# Raised by the driver for any database failure. Re-exported so services can
# handle it without importing psycopg themselves.
DatabaseError = psycopg.Error


@contextmanager
def session():
    """Yield one autocommit connection to share across many statements via conn=.

    This is the unit of work for batch jobs: one connection instead of one per
    statement. Each statement commits on its own, so no transaction is held open
    between statements (for example while waiting on a slow model call), and a
    failed statement does not poison the ones after it. When several statements
    must succeed or fail together, wrap them in ``with conn.transaction():``.
    """
    with connect(autocommit=True) as conn:
        yield conn


def query(sql: str, params: tuple = (), *, conn=None) -> list[dict]:
    """Run a SELECT and return all rows as a list of dictionaries."""
    if conn is not None:
        return _fetch_all(conn, sql, params)
    with connect() as own_conn:
        return _fetch_all(own_conn, sql, params)


def execute(sql: str, params: tuple = (), *, conn=None) -> None:
    """Run an INSERT/UPDATE/DELETE and commit it.

    When conn is given, the statement runs on that connection and is not
    committed here: a session() connection autocommits, and inside
    conn.transaction() the transaction block owns the commit.
    """
    if conn is not None:
        _run(conn, sql, params)
        return
    with connect() as own_conn:
        _run(own_conn, sql, params)
        own_conn.commit()


def _fetch_all(conn, sql: str, params: tuple) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def _run(conn, sql: str, params: tuple) -> None:
    with conn.cursor() as cur:
        cur.execute(sql, params)
