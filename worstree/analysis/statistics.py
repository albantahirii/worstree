"""S15 — structural statistics and measured memory footprint of a Trie."""
from __future__ import annotations

import sys
from collections import deque
from dataclasses import dataclass
from typing import List

from ..core import Trie


@dataclass
class TrieStatistics:
    words: int
    nodes: int
    total_characters: int     # Σ len(word): node count of a Trie with no prefix sharing
    prefix_sharing: float     # 1 − (nodes − 1) / total_characters
    height: int
    leaf_nodes: int
    average_branching: float  # mean children per internal node
    max_branching: int
    level_widths: List[int]   # nodes per depth (BFS)
    trie_bytes: int           # getsizeof sum: nodes + children dicts + word strings + I3 lists
    cached_nodes: int         # nodes holding an I3 sorted word list
    cache_bytes: int          # getsizeof of those lists (references only; strings are shared)
    hash_set_bytes: int       # same words in a Python set, for comparison
    bytes_per_word: float


def compute_statistics(trie: Trie) -> TrieStatistics:
    """Single BFS over all T nodes: O(T) time, O(width) queue space.

    Memory is the sum of shallow `sys.getsizeof` sizes of node objects,
    children dicts, stored word strings and I3 word lists. One-character keys are
    excluded because CPython caches them (Latin-1 range). This is a shallow, per-object
    estimate; the benchmark (S16) measures allocations with tracemalloc instead.
    """
    widths: List[int] = []
    total_chars = leaves = internal = children_total = max_branching = 0
    trie_bytes = hash_set_extra = cached_nodes = cache_bytes = 0
    queue = deque([(trie.root, 0)])
    while queue:
        node, depth = queue.popleft()
        if depth == len(widths):
            widths.append(0)
        widths[depth] += 1
        trie_bytes += sys.getsizeof(node) + sys.getsizeof(node.children)
        if node.cache is not None:
            cached_nodes += 1
            cache_bytes += sys.getsizeof(node.cache)
        if node.word is not None:
            total_chars += len(node.word)
            word_size = sys.getsizeof(node.word)
            trie_bytes += word_size
            hash_set_extra += word_size
        fan_out = len(node.children)
        if fan_out:
            internal += 1
            children_total += fan_out
            max_branching = max(max_branching, fan_out)
        else:
            leaves += 1
        queue.extend((child, depth + 1) for child in node.children.values())

    words = len(trie)
    # A set's table size depends only on its length; measure an equally sized one.
    hash_set_bytes = sys.getsizeof(set(range(words))) + hash_set_extra
    return TrieStatistics(
        words=words,
        nodes=trie.node_count,
        total_characters=total_chars,
        prefix_sharing=round(1 - (trie.node_count - 1) / total_chars, 4) if total_chars else 0.0,
        height=len(widths) - 1,
        leaf_nodes=leaves,
        average_branching=round(children_total / internal, 3) if internal else 0.0,
        max_branching=max_branching,
        level_widths=widths,
        trie_bytes=trie_bytes + cache_bytes,
        cached_nodes=cached_nodes,
        cache_bytes=cache_bytes,
        hash_set_bytes=hash_set_bytes,
        bytes_per_word=round((trie_bytes + cache_bytes) / words, 1) if words else 0.0,
    )
