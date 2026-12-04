"""S12 — word segmentation with dynamic programming over the Trie."""
from __future__ import annotations

from typing import List, Optional, Tuple

from ..core import Trie


def segment(trie: Trie, text: str) -> Optional[List[str]]:
    """Split `text` into stored words using the fewest words, or None if impossible.

    best[i] holds (word count, end of first word) for the optimal split of text[i:].
    Filling it right-to-left, one Trie walk from each i enumerates every
    dictionary word starting at i in a single pass, instead of n separate
    substring lookups. Time O(n·min(n, H)), space O(n).
    """
    n = len(text)
    best: List[Optional[Tuple[int, int]]] = [None] * (n + 1)
    best[n] = (0, n)
    for i in range(n - 1, -1, -1):
        node = trie.root
        for j in range(i, n):
            node = node.children.get(text[j])
            if node is None:
                break
            rest = best[j + 1]
            if node.word is not None and rest is not None:
                candidate = (rest[0] + 1, j + 1)
                # `<=` prefers the longer first word on ties (later j wins).
                if best[i] is None or candidate[0] <= best[i][0]:
                    best[i] = candidate
    if best[0] is None:
        return None
    words, i = [], 0
    while i < n:
        j = best[i][1]
        words.append(text[i:j])
        i = j
    return words
