"""Trie node: ordered children, end-of-word marker and the augmented fields of invariants I2 and I3."""
from __future__ import annotations

from typing import Dict, List, Optional


class TrieNode:
    """A single Trie node. `word` doubles as the end-of-word marker."""

    # __slots__ removes the per-instance __dict__: the dominant memory saving
    # for a structure with hundreds of thousands of small objects.
    __slots__ = ("children", "word", "frequency", "prefix_count", "cache")

    def __init__(self) -> None:
        self.children: Dict[str, TrieNode] = {}
        self.word: Optional[str] = None
        self.frequency: int = 0
        self.prefix_count: int = 0  # words stored in this subtree (invariant I2)
        self.cache: Optional[List[str]] = None  # sorted subtree words on large nodes (invariant I3)

    @property
    def is_end(self) -> bool:
        return self.word is not None

    def add_child(self, char: str) -> TrieNode:
        """Create a child for `char`, keeping `children` in ascending key order (invariant I1)."""
        child = TrieNode()
        children = self.children
        out_of_order = bool(children) and char < next(reversed(children))
        children[char] = child
        if out_of_order:
            # Rare, bounded by alphabet size: pay O(σ log σ) on write so reads never sort.
            self.children = dict(sorted(children.items()))
        return child
