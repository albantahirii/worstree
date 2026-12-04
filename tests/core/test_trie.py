"""Core Trie contract tests (SPEC §1, scenarios S01–S04, S06–S08)."""
import random

import pytest

from worstree.core import Trie, TrieNode
from worstree.core.trie import _end_nodes


@pytest.fixture
def trie() -> Trie:
    t = Trie()
    for word in ["car", "card", "care", "cart", "cat", "dog"]:
        t.insert(word)
    return t


def test_insert_reports_new_and_duplicate_words():
    """TRIE-1: duplicates are detected and do not change the structure."""
    t = Trie()
    assert t.insert("tree") is True
    nodes = t.node_count
    assert t.insert("tree") is False
    assert (len(t), t.node_count) == (1, nodes)


def test_search_matches_whole_words_only(trie):
    """TRIE-2"""
    assert trie.search("car") and trie.search("cart")
    assert not trie.search("ca")
    assert not trie.search("cars")


def test_starts_with(trie):
    """TRIE-3: includes the empty-prefix rule for an empty trie."""
    assert trie.starts_with("ca") and trie.starts_with("cart") and trie.starts_with("")
    assert not trie.starts_with("cb")
    assert not Trie().starts_with("")


def test_delete_keeps_words_that_share_the_prefix(trie):
    """TRIE-4: deleting an inner word only clears its end marker."""
    nodes = trie.node_count
    assert trie.delete("car") is True
    assert not trie.search("car")
    assert trie.complete("car") == ["card", "care", "cart"]
    assert trie.node_count == nodes


def test_delete_prunes_only_unused_nodes(trie):
    """TRIE-4: 'dog' owns 3 nodes, 'cart' owns 1 ('t')."""
    nodes = trie.node_count
    assert trie.delete("dog") and trie.delete("cart")
    assert trie.node_count == nodes - 4
    assert trie.search("car") and trie.search("card")
    assert trie.delete("dog") is False
    assert trie.delete("ca") is False


def test_complete_is_lexicographic_regardless_of_insert_order():
    """TRIE-5 + invariant I1."""
    words = ["banana", "band", "ban", "bandana", "apple", "bat", "b"]
    t = Trie()
    for w in reversed(words):
        t.insert(w)
    assert t.complete("") == sorted(words)
    assert t.complete("ban") == ["ban", "banana", "band", "bandana"]


def test_complete_limit_and_missing_prefix(trie):
    """TRIE-5"""
    assert trie.complete("car", limit=2) == ["car", "card"]
    assert trie.complete("x") == []
    assert trie.complete("car", limit=0) == []


def test_count_prefix(trie):
    """TRIE-6"""
    assert trie.count_prefix("ca") == 5
    assert trie.count_prefix("car") == 4
    assert trie.count_prefix("") == 6
    assert trie.count_prefix("z") == 0


def test_top_k_orders_by_frequency_then_word(trie):
    """TRIE-7 + TRIE-8"""
    trie.increment_frequency("cart", 5)
    trie.increment_frequency("card", 2)
    trie.increment_frequency("care", 2)
    assert trie.top_k("car", 3) == [("cart", 5), ("card", 2), ("care", 2)]
    assert trie.top_k("car", 10)[-1] == ("car", 0)
    with pytest.raises(KeyError):
        trie.increment_frequency("ca")


def test_input_contract():
    """TRIE-9"""
    t = Trie()
    with pytest.raises(ValueError):
        t.insert("")
    with pytest.raises(TypeError):
        t.insert(42)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        t.starts_with(None)  # type: ignore[arg-type]


def test_unicode_words_are_ordered_by_code_point():
    """SYS-7: Albanian letters ç/ë sort after z."""
    t = Trie()
    for w in ["çelës", "zog", "ëndërr", "dorë"]:
        t.insert(w)
    assert t.complete("") == ["dorë", "zog", "çelës", "ëndërr"]
    assert t.search("çelës") and not t.search("celes")


def _distinct_prefixes(words) -> int:
    return len({w[:i] for w in words for i in range(1, len(w) + 1)})


def _check_prefix_counts(node: TrieNode) -> int:
    total = (node.word is not None) + sum(_check_prefix_counts(c) for c in node.children.values())
    assert node.prefix_count == total
    return total


def _check_caches(node: TrieNode, threshold: int) -> None:
    """I3: large nodes hold a cache, and every cache equals the sorted subtree words."""
    if node.prefix_count >= threshold:
        assert node.cache is not None
    if node.cache is not None:
        assert node.prefix_count >= threshold // 2
        assert node.cache == sorted(n.word for n in _end_nodes(node))
    for child in node.children.values():
        _check_caches(child, threshold)


@pytest.mark.parametrize("threshold", [None, 8])
def test_random_operations_match_reference_model(threshold):
    """TRIE-1..6, I1–I3: 4,000 seeded random operations against a Python set.

    With threshold 8 the subtrees repeatedly cross the cache limits in both directions.
    """
    rng = random.Random(2026)
    t, model = Trie(cache_threshold=threshold), set()
    for step in range(4000):
        word = "".join(rng.choice("abc") for _ in range(rng.randint(1, 5)))
        if rng.random() < 0.6:
            assert t.insert(word) == (word not in model)
            model.add(word)
        else:
            assert t.delete(word) == (word in model)
            model.discard(word)
        prefix = word[: rng.randint(0, len(word))]
        expected = sorted(w for w in model if w.startswith(prefix))
        assert t.complete(prefix) == expected
        assert t.count_prefix(prefix) == len(expected)
        if threshold and step % 50 == 0:
            _check_caches(t.root, threshold)
    assert len(t) == len(model)
    assert t.node_count == 1 + _distinct_prefixes(model)
    _check_prefix_counts(t.root)
    if threshold:
        _check_caches(t.root, threshold)


def test_cache_threshold_transitions_and_copy_safety():
    """I3: built at T, kept down to T // 2 (hysteresis), dropped below; results are copies."""
    t = Trie(cache_threshold=4)
    for w in ["ab", "ad", "ac"]:
        t.insert(w)
    assert t.node_for("a").cache is None
    t.insert("aa")
    assert t.node_for("a").cache == ["aa", "ab", "ac", "ad"]
    returned = t.complete("a")
    returned.append("zz")
    returned[0] = "corrupted"
    assert t.complete("a") == ["aa", "ab", "ac", "ad"]
    assert t.complete("a", limit=2) == ["aa", "ab"]
    t.delete("ab")
    t.delete("ad")
    assert t.node_for("a").cache == ["aa", "ac"]  # 2 == T // 2: still cached
    t.delete("aa")
    assert t.node_for("a").cache is None
    assert t.complete("a") == ["ac"]
