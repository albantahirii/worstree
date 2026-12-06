"""Application façade over Trie, algorithms, lock and database; shared by the CLI and the API."""
from __future__ import annotations

import threading
import time
from dataclasses import asdict
from typing import Any, Callable, Dict, List, Optional, Tuple, TypeVar

from . import algorithms
from .analysis.statistics import TrieStatistics, compute_statistics
from .concurrency.rwlock import ReadWriteLock
from .config import Settings
from .core import Trie
from .io.loader import LoadReport, load_dictionary
from .storage.database import Database
from .validation import (
    ValidationError, validate_pattern, validate_prefix, validate_text, validate_word,
)

T = TypeVar("T")
TRAVERSAL_ORDERS = ("dfs", "bfs")


class WorstreeEngine:
    """Process-wide owner of the in-memory index (Singleton, SYS-1).

    Application code calls `instance()`, so every HTTP handler thread shares
    one Trie that is built once. Tests may construct isolated engines directly.
    The singleton is per process: the CLI and the API server each hold their
    own engine and share state only through SQLite.

    Concurrency: queries hold the read lock; mutations hold the write lock and
    commit to SQLite *before* touching the Trie, so a failed commit leaves
    memory unchanged (SYS-3).
    """

    _instance: Optional["WorstreeEngine"] = None
    _instance_lock = threading.Lock()

    @classmethod
    def instance(cls, settings: Optional[Settings] = None) -> "WorstreeEngine":
        # Double-checked locking: the lock is only taken while no instance exists.
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    cls._instance = cls(settings or Settings.from_env())
        return cls._instance

    @classmethod
    def reset_instance(cls) -> None:
        """Drop the shared instance (tests and controlled restarts only)."""
        with cls._instance_lock:
            if cls._instance is not None:
                cls._instance.close()
            cls._instance = None

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._lock = ReadWriteLock()
        self._db = Database(settings.database_path)
        self._trie = Trie()
        self._dictionary = ""
        self._load_report: Optional[LoadReport] = None
        self._version = 0  # bumped on every structural change; keys the statistics cache
        self._stats_cache: Optional[Tuple[int, TrieStatistics]] = None
        try:
            self.load(settings.dictionary)
        except BaseException:
            self._db.close()  # the half-built engine is discarded; do not leak its connection
            raise

    def close(self) -> None:
        self._db.close()

    # --- dictionary (S05) ----------------------------------------------------------

    def available_dictionaries(self) -> List[str]:
        return sorted(p.name for p in self.settings.dictionaries_dir.glob("*.txt"))

    def load(self, name: str) -> LoadReport:
        """Build a new Trie outside the lock, then replay persisted state and swap (SYS-4, SYS-6)."""
        if name not in self.available_dictionaries():
            raise ValidationError(f"unknown dictionary: {name}")
        trie = Trie()
        report = load_dictionary(self.settings.dictionaries_dir / name, trie)
        with self._lock.write():
            # Replaying under the write lock means no mutation can commit between replay and swap.
            for word, action in self._db.mutations(name):
                trie.delete(word)  # no-op unless the file has the word
                if action == "insert":
                    # An "insert" row for a file word means it was deleted and re-added, which
                    # restarted its frequency at 0; delete + insert replays exactly that.
                    trie.insert(word)
            for word, count in self._db.selections(name):
                if trie.search(word):
                    trie.increment_frequency(word, count)
            self._trie, self._dictionary, self._load_report = trie, name, report
            self._version += 1
        return report

    def info(self) -> Dict[str, Any]:
        with self._lock.read():
            return {
                "dictionary": self._dictionary,
                "dictionaries": self.available_dictionaries(),
                "words": len(self._trie),
                "nodes": self._trie.node_count,
                "load_report": asdict(self._load_report) if self._load_report else None,
            }

    def words(self) -> List[str]:
        """Snapshot of all words in lexicographic order (benchmark input)."""
        with self._lock.read():
            return self._trie.complete("")

    # --- S01–S04: basic operations with real execution traces -----------------------
    # Traced timings include the cost of recording the trace; benchmarks time untraced calls.

    def search(self, raw: str) -> Dict[str, Any]:
        word = validate_word(raw)
        trace: List[Tuple[str, str]] = []
        found, us = self._timed_read("search", word, lambda t: t.search(word, trace), int)
        return {"word": word, "found": found, "trace": trace, "elapsed_us": us}

    def starts_with(self, raw: str) -> Dict[str, Any]:
        prefix = validate_prefix(raw)
        trace: List[Tuple[str, str]] = []
        (found, count), us = self._timed_read(
            "starts_with", prefix, lambda t: (t.starts_with(prefix, trace), t.count_prefix(prefix)),
            lambda r: r[1])
        return {"prefix": prefix, "found": found, "count": count, "trace": trace, "elapsed_us": us}

    def insert(self, raw: str) -> Dict[str, Any]:
        word = validate_word(raw)
        trace: List[Tuple[str, str]] = []
        with self._lock.write():
            trie = self._trie
            if not trie.search(word):
                self._db.record_mutation(self._dictionary, word, "insert")
            before = trie.node_count
            started = time.perf_counter_ns()
            inserted = trie.insert(word, trace=trace)
            us = _elapsed_us(started)
            if inserted:
                self._version += 1
            created = trie.node_count - before
        return {"word": word, "inserted": inserted, "nodes_created": created, "trace": trace, "elapsed_us": us}

    def delete(self, raw: str) -> Dict[str, Any]:
        word = validate_word(raw)
        trace: List[Tuple[str, str]] = []
        with self._lock.write():
            trie = self._trie
            if trie.search(word):
                self._db.record_mutation(self._dictionary, word, "delete")
            before = trie.node_count
            started = time.perf_counter_ns()
            deleted = trie.delete(word, trace=trace)
            us = _elapsed_us(started)
            if deleted:
                self._version += 1
            pruned = before - trie.node_count
        return {"word": word, "deleted": deleted, "nodes_pruned": pruned, "trace": trace, "elapsed_us": us}

    # --- S06–S08: autocomplete -------------------------------------------------------

    def complete(self, raw: str, limit: Optional[int] = None) -> Dict[str, Any]:
        """S06: all completions (limit=None, the official requirement) or the first `limit`."""
        prefix = validate_prefix(raw)
        # Results and total come from one read-locked state (S08 count adds only O(L)).
        (results, total), us = self._timed_read(
            "complete", prefix, lambda t: (t.complete(prefix, limit), t.count_prefix(prefix)),
            lambda r: len(r[0]))
        return {"prefix": prefix, "results": results, "returned": len(results), "total": total,
                "limit": limit, "elapsed_us": us}

    def top_k(self, raw: str, k: int) -> Dict[str, Any]:
        """S07: ranked by learned frequency. Visits the whole subtree, unlike `complete` with a limit."""
        prefix = validate_prefix(raw)
        ranked, us = self._timed_read("top_k", prefix, lambda t: t.top_k(prefix, k), len)
        return {"prefix": prefix, "k": k, "elapsed_us": us,
                "results": [{"word": w, "frequency": f} for w, f in ranked]}

    def select(self, raw: str) -> Dict[str, Any]:
        """S07-R1: a chosen completion gains one frequency point, persisted first."""
        word = validate_word(raw)
        with self._lock.write():
            if not self._trie.search(word):
                raise LookupError(f"'{word}' is not in the dictionary")
            self._db.record_selection(self._dictionary, word)
            frequency = self._trie.increment_frequency(word)
        return {"word": word, "frequency": frequency}

    # --- S09–S14: algorithms ---------------------------------------------------------

    def fuzzy(self, raw: str, max_distance: int) -> Dict[str, Any]:
        word = validate_word(raw)
        (result, total_nodes), us = self._timed_read(
            "fuzzy", word, lambda t: (algorithms.fuzzy_search(t, word, max_distance), t.node_count),
            lambda r: len(r[0].matches))
        return {"word": word, "max_distance": max_distance, "elapsed_us": us,
                "results": [{"word": w, "distance": d} for w, d in result.matches],
                "visited_nodes": result.visited_nodes, "total_nodes": total_nodes}

    def pattern(self, raw: str, limit: Optional[int] = None) -> Dict[str, Any]:
        pattern = validate_pattern(raw)
        (matches, total), us = self._timed_read(
            "pattern", pattern, lambda t: algorithms.wildcard_search(t, pattern, limit), lambda r: r[1])
        return {"pattern": pattern, "results": matches, "total": total, "elapsed_us": us}

    def longest_prefix(self, raw: str) -> Dict[str, Any]:
        text = validate_text(raw)
        match, us = self._timed_read("longest_prefix", text,
                                     lambda t: algorithms.longest_prefix_match(t, text), lambda m: int(m is not None))
        return {"text": text, "match": match, "elapsed_us": us}

    def segment(self, raw: str) -> Dict[str, Any]:
        text = validate_text(raw)
        words, us = self._timed_read("segment", text, lambda t: algorithms.segment(t, text),
                                     lambda w: len(w or []))
        return {"text": text, "words": words, "elapsed_us": us}

    def extend(self, raw: str) -> Dict[str, Any]:
        prefix = validate_prefix(raw)
        extension, us = self._timed_read("extend", prefix, lambda t: algorithms.tab_extension(t, prefix),
                                         lambda e: int(e is not None))
        return {"prefix": prefix, "extension": extension, "elapsed_us": us}

    def traverse(self, raw: str, order: str, max_nodes: int, max_depth: Optional[int] = None) -> Dict[str, Any]:
        prefix = validate_prefix(raw)
        if order not in TRAVERSAL_ORDERS:
            raise ValidationError(f"order must be one of {', '.join(TRAVERSAL_ORDERS)}")
        walk = algorithms.dfs_order if order == "dfs" else algorithms.bfs_order
        nodes, us = self._timed_read(order, prefix, lambda t: walk(t, prefix, max_nodes, max_depth), len)
        return {"prefix": prefix, "order": order, "nodes": nodes, "elapsed_us": us}

    def tree(self, raw: str, max_depth: int, max_nodes: int) -> Dict[str, Any]:
        prefix = validate_prefix(raw)
        with self._lock.read():
            view = algorithms.export_subtree(self._trie, prefix, max_depth, max_nodes)
        return {"prefix": prefix, "tree": view}

    # --- S15 and history -------------------------------------------------------------

    def statistics(self) -> Dict[str, Any]:
        with self._lock.read():
            cached = self._stats_cache
            if cached is None or cached[0] != self._version:
                cached = (self._version, compute_statistics(self._trie))
                self._stats_cache = cached  # benign race: concurrent readers compute equal values
        return asdict(cached[1])

    def history(self, limit: int = 20) -> List[Dict[str, Any]]:
        return self._db.recent_queries(limit)

    # --- helpers ---------------------------------------------------------------------

    def _timed_read(self, operation: str, query: str, fn: Callable[[Trie], T],
                    count: Callable[[T], int]) -> Tuple[T, float]:
        """Run `fn` under the read lock, time only the algorithm, then log outside the lock."""
        with self._lock.read():
            started = time.perf_counter_ns()
            result = fn(self._trie)
            us = _elapsed_us(started)
        self._db.log_query(operation, query, count(result), us)
        return result, us


def _elapsed_us(started_ns: int) -> float:
    return round((time.perf_counter_ns() - started_ns) / 1000, 2)
