"""Scenario tests S09–S14, checked against independent reference implementations."""
import fnmatch
import random

import pytest

from worstree.algorithms import (
    bfs_order, complete_recursive, dfs_order, export_subtree, fuzzy_search,
    longest_prefix_match, segment, tab_extension, wildcard_search,
)
from worstree.core import Trie

WORDS = ["a", "an", "and", "ant", "apple", "application", "apply", "band", "bandana",
         "the", "then", "there", "quick", "brown", "fox", "algorithm", "algorithms"]


@pytest.fixture(scope="module")
def trie() -> Trie:
    t = Trie()
    for w in WORDS:
        t.insert(w)
    return t


def _levenshtein(a: str, b: str) -> int:
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, cb in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (ca != cb))
    return row[-1]


@pytest.mark.parametrize("query", ["aple", "algoritm", "bnd", "thre", "xyz", "fox"])
def test_fuzzy_matches_brute_force(trie, query):
    """S09-R1: same result as computing the distance to every word."""
    for d in range(4):
        expected = sorted(((w, _levenshtein(query, w)) for w in WORDS if _levenshtein(query, w) <= d),
                          key=lambda m: (m[1], m[0]))
        assert fuzzy_search(trie, query, d).matches == expected


def test_fuzzy_prunes_and_validates(trie):
    """S09-R1: pruning visits fewer nodes than the trie holds; distance is bounded."""
    assert fuzzy_search(trie, "fox", 1).visited_nodes < trie.node_count
    with pytest.raises(ValueError):
        fuzzy_search(trie, "fox", 4)


@pytest.mark.parametrize("pattern", ["a?d", "a*", "*a*", "b*a", "?", "app*n", "*s", "**", "z*"])
def test_wildcard_matches_fnmatch(trie, pattern):
    """S10-R1: same language as fnmatch for `?` and `*`; sorted, unique, total reported."""
    expected = sorted(w for w in WORDS if fnmatch.fnmatchcase(w, pattern))
    assert wildcard_search(trie, pattern) == (expected, len(expected))
    assert wildcard_search(trie, pattern, limit=2) == (expected[:2], len(expected))


def test_longest_prefix_match(trie):
    """S11-R1"""
    assert longest_prefix_match(trie, "applications") == "application"
    assert longest_prefix_match(trie, "antenna") == "ant"
    assert longest_prefix_match(trie, "zebra") is None


def test_segmentation(trie):
    """S12-R1: fewest words; None when impossible."""
    assert segment(trie, "thequickbrownfox") == ["the", "quick", "brown", "fox"]
    assert segment(trie, "bandanaapple") == ["bandana", "apple"]
    assert segment(trie, "thex") is None


def test_tab_extension(trie):
    """S13-R1: extends until a branch or a word end."""
    assert tab_extension(trie, "alg") == "algorithm"
    assert tab_extension(trie, "appl") == "appl"   # branches into i / e / y
    assert tab_extension(trie, "qu") == "quick"
    assert tab_extension(trie, "zz") is None


def test_recursive_dfs_equals_iterative_on_random_trie():
    """S14-R1: recursive and iterative DFS agree for every prefix and limit."""
    rng = random.Random(7)
    t = Trie()
    for _ in range(2000):
        t.insert("".join(rng.choice("abcd") for _ in range(rng.randint(1, 7))))
    for prefix in ["", "a", "bc", "dda", "zz"]:
        for limit in (None, 0, 1, 25):
            assert complete_recursive(t, prefix, limit) == t.complete(prefix, limit)


def test_dfs_and_bfs_visit_orders(trie):
    """S14-R1: DFS goes deep first, BFS returns non-decreasing depths."""
    dfs = [n["path"] for n in dfs_order(trie, "an", 10)]
    assert dfs == ["an", "and", "ant"]
    bfs = bfs_order(trie, "a", 50)
    depths = [n["depth"] for n in bfs]
    assert depths == sorted(depths) and bfs[0]["path"] == "a"
    assert len(bfs_order(trie, "", 5)) == 5
    # With the same depth, traversals visit exactly the nodes the exported tree draws (UI animation).
    def paths(view):
        return {view["path"]} | {p for c in view["children"] for p in paths(c)}
    drawn = paths(export_subtree(trie, "a", 2, 300))
    assert {n["path"] for n in dfs_order(trie, "a", 300, 2)} == drawn
    assert {n["path"] for n in bfs_order(trie, "a", 300, 2)} == drawn


def test_export_subtree_respects_budget(trie):
    """S14-R1: bounded export with hidden-children bookkeeping."""
    view = export_subtree(trie, "ban", max_depth=2, max_nodes=3)
    assert view["path"] == "ban" and view["count"] == 2
    assert [c["path"] for c in view["children"]] == ["band"]
    assert view["children"][0]["children"][0]["path"] == "banda"
    assert export_subtree(trie, "zz", 3, 10) is None


def test_trace_records_real_steps():
    """Insert/search/delete expose the steps they actually executed (used by the UI)."""
    t = Trie()
    t.insert("car")
    trace = []
    t.insert("cat", trace=trace)
    assert trace == [("visit", "c"), ("visit", "ca"), ("create", "cat"), ("mark", "cat")]
    trace = []
    t.search("cow", trace=trace)
    assert trace == [("visit", "c"), ("miss", "co")]
    trace = []
    t.delete("cat", trace=trace)
    assert trace == [("visit", "c"), ("visit", "ca"), ("visit", "cat"), ("unmark", "cat"), ("prune", "cat")]
