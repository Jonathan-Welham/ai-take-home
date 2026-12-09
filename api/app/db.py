"""Database access helpers.

Thin wrapper over psycopg. Each standalone query() or execute() opens its own
connection, which is cheap at the volumes here. Code that issues many statements
in a row can use session() to share one connection instead.
"""

from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from app.config import DATABASE_URL


def connect():
    """Open a new database connection with dict-style rows."""
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


@contextmanager
def session():
    """Yield one connection shared by every query passed it via conn=.

    Commits when the block exits cleanly and rolls back when it raises. Callers
    that want a shorter transaction can call conn.commit() inside the block.
    """
    with connect() as conn:
        yield conn


def query(sql: str, params: tuple = (), *, conn=None) -> list[dict]:
    """Run a SELECT and return all rows as a list of dictionaries."""
    if conn is not None:
        return _fetch_all(conn, sql, params)
    with connect() as own_conn:
        return _fetch_all(own_conn, sql, params)


def execute(sql: str, params: tuple = (), *, conn=None) -> None:
    """Run an INSERT/UPDATE/DELETE and commit it.

    When conn is given, the statement joins that connection's transaction and
    is not committed here; the owner of the connection decides when to commit.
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
