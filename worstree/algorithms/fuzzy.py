"""S09 — spelling suggestions: bounded Levenshtein distance computed over the Trie."""
from __future__ import annotations

from typing import List, NamedTuple, Sequence, Tuple

from ..core import Trie

MAX_DISTANCE = 3


class FuzzyResult(NamedTuple):
    matches: List[Tuple[str, int]]  # (word, distance), sorted by distance then word
    visited_nodes: int  # evidence of pruning: compare with Trie.node_count


def fuzzy_search(trie: Trie, word: str, max_distance: int) -> FuzzyResult:
    """Stored words within `max_distance` edits of `word`.

    One DP row of the edit-distance matrix is computed per Trie node, so words
    sharing a prefix share the rows for that prefix. A subtree is pruned once
    the row minimum exceeds `max_distance`, because row minima never decrease
    along a path. Time O(S_v·L) for S_v visited nodes; space O(L·H) for the rows on the stack.
    """
    if not 0 <= max_distance <= MAX_DISTANCE:
        raise ValueError(f"max_distance must be between 0 and {MAX_DISTANCE}")
    matches: List[Tuple[str, int]] = []
    visited = 0
    first_row = list(range(len(word) + 1))
    stack = [(child, char, first_row) for char, child in trie.root.children.items()]
    while stack:
        node, char, previous = stack.pop()
        visited += 1
        row = _next_row(previous, word, char)
        if node.word is not None and row[-1] <= max_distance:
            matches.append((node.word, row[-1]))
        if min(row) <= max_distance:
            stack.extend((child, c, row) for c, child in node.children.items())
    matches.sort(key=lambda m: (m[1], m[0]))
    return FuzzyResult(matches, visited)


def _next_row(previous: Sequence[int], word: str, char: str) -> List[int]:
    row = [previous[0] + 1]
    for i, target in enumerate(word, start=1):
        substitution = previous[i - 1] + (target != char)
        row.append(min(row[i - 1] + 1, previous[i] + 1, substitution))
    return row
