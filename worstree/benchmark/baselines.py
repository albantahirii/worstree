"""Alternative structures answering the same queries as the Trie (S16 baselines).

All indexes are built from the same lexicographically sorted word list and
return identical result lists, so timings compare equivalent work.
"""
from __future__ import annotations

from bisect import bisect_left, insort
from typing import Iterable, List

# Larger than any code point that can follow a prefix: upper bound of a prefix range.
_MAX_CHAR = "\U0010FFFF"


class LinearListIndex:
    """Unindexed list: every query scans all N words. O(N·L) per query."""

    def __init__(self, sorted_words: Iterable[str]) -> None:
        self.words: List[str] = list(sorted_words)

    def search(self, word: str) -> bool:
        return word in self.words

    def starts_with(self, prefix: str) -> bool:
        return any(w.startswith(prefix) for w in self.words)

    def complete(self, prefix: str) -> List[str]:
        return [w for w in self.words if w.startswith(prefix)]  # input order is already sorted


class HashSetIndex:
    """Hash set: O(L) exact search, but prefixes still need a full scan plus a sort."""

    def __init__(self, sorted_words: Iterable[str]) -> None:
        self.words = set(sorted_words)

    def search(self, word: str) -> bool:
        return word in self.words

    def starts_with(self, prefix: str) -> bool:
        return any(w.startswith(prefix) for w in self.words)

    def complete(self, prefix: str) -> List[str]:
        return sorted(w for w in self.words if w.startswith(prefix))  # O(N·L + M log M)

    def insert(self, word: str) -> bool:
        before = len(self.words)
        self.words.add(word)  # O(L) average
        return len(self.words) > before


class SortedArrayIndex:
    """Sorted array + binary search: a prefix is a contiguous range. O(L log N + M)."""

    def __init__(self, sorted_words: Iterable[str]) -> None:
        self.words: List[str] = list(sorted_words)

    def search(self, word: str) -> bool:
        i = bisect_left(self.words, word)
        return i < len(self.words) and self.words[i] == word

    def starts_with(self, prefix: str) -> bool:
        i = bisect_left(self.words, prefix)
        return i < len(self.words) and self.words[i].startswith(prefix)

    def complete(self, prefix: str) -> List[str]:
        lo = bisect_left(self.words, prefix)
        hi = bisect_left(self.words, prefix + _MAX_CHAR, lo)
        return self.words[lo:hi]

    def insert(self, word: str) -> bool:
        if self.search(word):
            return False
        insort(self.words, word)  # O(log N) search, but O(N) element shifting
        return True
