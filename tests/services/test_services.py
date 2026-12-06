"""Validation, loading, statistics, database consistency, concurrency and the singleton."""
import dataclasses
import sqlite3
import threading

import pytest

from worstree.analysis.statistics import compute_statistics
from worstree.concurrency.rwlock import ReadWriteLock
from worstree.core import Trie
from worstree.engine import WorstreeEngine
from worstree.io.loader import DictionaryError, load_dictionary
from worstree.validation import ValidationError, validate_int, validate_prefix, validate_word

# --- validation and loading (SYS-7, S05) -----------------------------------------------

def test_validation_normalises_and_rejects():
    """SYS-7: NFC + lower-case; decomposed 'ë' equals the precomposed code point."""
    assert validate_word("  Shkollë ") == "shkollë"
    assert validate_word("shkollë") == "shkollë"
    assert validate_word("well-known") == "well-known"
    assert validate_prefix("") == ""
    for bad in ["", "two words", "abc1", "-abc", "a" * 65]:
        with pytest.raises(ValidationError):
            validate_word(bad)
    assert validate_int("5", "k", 1, 10) == 5 and validate_int(None, "k", 1, 10, 3) == 3
    with pytest.raises(ValidationError):
        validate_int("11", "k", 1, 10)


def test_loader_reports_every_line(tmp_path):
    """S05-R1/R2: comments skipped, frequencies parsed, invalid and duplicate lines counted."""
    path = tmp_path / "d.txt"
    path.write_text("# comment\n\nTree\ntree\ntrie\t7\nbad word\nnode\t-1\n", encoding="utf-8")
    trie = Trie()
    report = load_dictionary(path, trie)
    assert (report.lines, report.accepted, report.duplicates, report.invalid) == (5, 2, 1, 2)
    assert [line for line, _ in report.errors] == [6, 7]
    assert trie.frequency("trie") == 7
    with pytest.raises(DictionaryError):
        load_dictionary(tmp_path / "missing.txt", Trie())


def test_statistics_on_known_trie():
    """S15: exact counts on a hand-checkable trie."""
    trie = Trie()
    for w in ["car", "cart", "cat"]:
        trie.insert(w)
    s = compute_statistics(trie)
    # root, c, ca, car, cart, cat = 6 nodes; 10 characters stored in 5 non-root nodes.
    assert (s.words, s.nodes, s.total_characters, s.height) == (3, 6, 10, 4)
    assert s.level_widths == [1, 1, 1, 2, 1] and s.leaf_nodes == 2 and s.max_branching == 2
    assert s.prefix_sharing == 0.5


# --- concurrency (SYS-2) -----------------------------------------------------------------

def test_rwlock_allows_concurrent_readers_and_excludes_writers():
    lock = ReadWriteLock()
    both_inside = threading.Barrier(2, timeout=2)

    def reader():
        with lock.read():
            both_inside.wait()  # would time out if readers were mutually exclusive

    threads = [threading.Thread(target=reader) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    counter = {"value": 0}

    def writer():
        for _ in range(2000):
            with lock.write():
                current = counter["value"]
                counter["value"] = current + 1

    threads = [threading.Thread(target=writer) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert counter["value"] == 8000


def test_concurrent_reads_and_writes_stay_consistent(engine):
    """Writers insert/delete while readers check total == returned (K2: one locked state).

    532 words remain under "conc", above the default I3 threshold (500), so the cached
    list is built and maintained while readers run.
    """
    errors = []

    def writer(n):
        for i in range(200):
            word = f"conc{chr(97 + n)}{chr(97 + i % 26)}{chr(97 + i // 26)}"
            engine.insert(word)
            if i % 3 == 0:
                engine.delete(word)

    def reader():
        for _ in range(60):
            r = engine.complete("conc")
            if r["total"] != r["returned"] or r["results"] != sorted(r["results"]):
                errors.append(r)

    threads = [threading.Thread(target=writer, args=(n,)) for n in range(4)]
    threads += [threading.Thread(target=reader) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    result = engine.complete("conc")
    assert result["total"] == result["returned"] == 4 * (200 - 67)
    assert engine.statistics()["cached_nodes"] > 0  # the "conc" subtree is served from I3


# --- persistence and consistency (SYS-3, SYS-6, S07-R1) ---------------------------------

def test_state_survives_restart(settings):
    first = WorstreeEngine(settings)
    assert first.insert("cargo")["nodes_created"] == 2
    assert first.insert("cargo")["inserted"] is False  # duplicate insertion
    first.delete("car")                                # shared prefix with card/care/cart
    first.select("cart")
    first.select("cart")
    first.close()

    second = WorstreeEngine(settings)
    assert second.search("cargo")["found"] and not second.search("car")["found"]
    assert second.complete("car")["results"] == ["card", "care", "cargo", "cart"]
    assert second.top_k("car", 1)["results"] == [{"word": "cart", "frequency": 2}]
    second.close()

    # A file word deleted and re-added restarts at frequency 0, both live and after a restart.
    (settings.dictionaries_dir / "ranked.txt").write_text("card\t5\ncare\n", encoding="utf-8")
    ranked = dataclasses.replace(settings, dictionary="ranked.txt")
    third = WorstreeEngine(ranked)
    third.delete("card")
    third.insert("card")
    third.select("card")
    live = third.top_k("car", 2)["results"]
    third.close()
    fourth = WorstreeEngine(ranked)
    assert fourth.top_k("car", 2)["results"] == live == [{"word": "card", "frequency": 1},
                                                          {"word": "care", "frequency": 0}]
    fourth.close()


def test_failed_commit_leaves_trie_unchanged(engine, monkeypatch):
    def broken(*_):
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(engine._db, "record_mutation", broken)
    with pytest.raises(sqlite3.OperationalError):
        engine.insert("cargo")
    with pytest.raises(sqlite3.OperationalError):
        engine.delete("cat")
    assert not engine.search("cargo")["found"] and engine.search("cat")["found"]


def test_select_unknown_word_is_rejected(engine):
    with pytest.raises(LookupError):
        engine.select("unknown")


# --- singleton (SYS-1) -------------------------------------------------------------------

def test_singleton_is_thread_safe(settings):
    WorstreeEngine.reset_instance()
    start = threading.Barrier(16)
    seen = []

    def grab():
        start.wait()
        seen.append(WorstreeEngine.instance(settings))

    threads = [threading.Thread(target=grab) for _ in range(16)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    try:
        assert len({id(e) for e in seen}) == 1
        assert WorstreeEngine.instance() is seen[0]
    finally:
        WorstreeEngine.reset_instance()
