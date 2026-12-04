"""SQLite persistence: user mutations, learned selection counts and a query log (SYS-3, SYS-6)."""
from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Tuple

_SCHEMA = """
CREATE TABLE IF NOT EXISTS word_mutations (
    dictionary TEXT NOT NULL,
    word       TEXT NOT NULL,
    action     TEXT NOT NULL CHECK (action IN ('insert', 'delete')),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (dictionary, word)
);
CREATE TABLE IF NOT EXISTS word_selections (
    dictionary TEXT NOT NULL,
    word       TEXT NOT NULL,
    count      INTEGER NOT NULL CHECK (count > 0),
    PRIMARY KEY (dictionary, word)
);
CREATE TABLE IF NOT EXISTS query_log (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    operation    TEXT NOT NULL,
    query        TEXT NOT NULL,
    result_count INTEGER NOT NULL,
    elapsed_us   REAL NOT NULL,
    created_at   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


class Database:
    """One shared connection guarded by a mutex.

    SQLite allows a single writer at a time anyway, so serialising access in
    the process costs nothing and avoids one connection per request thread.
    WAL mode lets the CLI and the API server (separate processes) share the file.
    """

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._mutex = threading.Lock()
        self._conn = sqlite3.connect(str(path), check_same_thread=False, timeout=5.0)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(_SCHEMA)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Atomic unit of work: commit on success, roll back on any exception."""
        with self._mutex, self._conn:
            yield self._conn

    def close(self) -> None:
        with self._mutex:
            self._conn.close()

    # --- mutations -------------------------------------------------------------------

    def record_mutation(self, dictionary: str, word: str, action: str) -> None:
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO word_mutations (dictionary, word, action) VALUES (?, ?, ?) "
                "ON CONFLICT (dictionary, word) DO UPDATE SET action = excluded.action, "
                "updated_at = CURRENT_TIMESTAMP",
                (dictionary, word, action),
            )
            if action == "delete":
                conn.execute("DELETE FROM word_selections WHERE dictionary = ? AND word = ?",
                             (dictionary, word))

    def mutations(self, dictionary: str) -> List[Tuple[str, str]]:
        with self.transaction() as conn:
            return conn.execute(
                "SELECT word, action FROM word_mutations WHERE dictionary = ? ORDER BY updated_at, word",
                (dictionary,),
            ).fetchall()

    # --- learned frequencies -----------------------------------------------------------

    def record_selection(self, dictionary: str, word: str) -> int:
        with self.transaction() as conn:
            (count,) = conn.execute(
                "INSERT INTO word_selections (dictionary, word, count) VALUES (?, ?, 1) "
                "ON CONFLICT (dictionary, word) DO UPDATE SET count = count + 1 RETURNING count",
                (dictionary, word),
            ).fetchone()
            return count

    def selections(self, dictionary: str) -> List[Tuple[str, int]]:
        with self.transaction() as conn:
            return conn.execute(
                "SELECT word, count FROM word_selections WHERE dictionary = ?", (dictionary,)
            ).fetchall()

    # --- query log ---------------------------------------------------------------------

    def log_query(self, operation: str, query: str, result_count: int, elapsed_us: float) -> None:
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO query_log (operation, query, result_count, elapsed_us) VALUES (?, ?, ?, ?)",
                (operation, query, result_count, elapsed_us),
            )

    def recent_queries(self, limit: int) -> List[Dict[str, Any]]:
        with self.transaction() as conn:
            rows = conn.execute(
                "SELECT operation, query, result_count, elapsed_us, created_at "
                "FROM query_log ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        keys = ("operation", "query", "result_count", "elapsed_us", "created_at")
        return [dict(zip(keys, row)) for row in rows]
