from __future__ import annotations

import heapq
from bisect import bisect_left, insort
from typing import Iterator, List, Optional, Tuple

from .node import TrieNode

# Optional execution trace: (event, path) pairs recorded while an operation runs.
# Events: visit, create, miss, mark, exists, unmark, prune.
Trace = List[Tuple[str, str]]


class Trie:
    """Prefix tree over Unicode strings (contracts TRIE-1..9 in docs/spec/SPEC.md).

    Complexity notation: L = key length, S = subtree size, M = matches, k = limit.

    `cache_threshold` (T) enables invariant I3: a node holding at least T words keeps
    its words as a sorted list, so `complete` on a large subtree is a list copy instead
    of a traversal. The list is dropped below T // 2 (hysteresis avoids rebuilding it
    on every insert/delete at the boundary). None disables the cache.
    """

    def __init__(self, cache_threshold: Optional[int] = 500) -> None:
        if cache_threshold is not None and cache_threshold < 1:
            raise ValueError("cache_threshold must be positive or None")
        self._root = TrieNode()
        self._node_count = 1
        self._cache_threshold = cache_threshold
        self._cache_drop = None if cache_threshold is None else cache_threshold // 2

    @property
    def cache_threshold(self) -> Optional[int]:
        return self._cache_threshold

    @property
    def root(self) -> TrieNode:
        return self._root

    @property
    def node_count(self) -> int:
        """Number of nodes including the root."""
        return self._node_count

    def __len__(self) -> int:
        return self._root.prefix_count

    def __contains__(self, word: object) -> bool:
        return isinstance(word, str) and self.search(word)

    # --- S01–S04: basic operations -------------------------------------------------

    def insert(self, word: str, frequency: int = 0, trace: Optional[Trace] = None) -> bool:
        """Add `word`; return False if it was already present.

        O(L) walk, at most one O(σ log σ) re-sort (I1), and per cached ancestor a an
        `insort`: O(log M_a) comparisons + up to M_a shifted references (I3). An ancestor
        that reaches the threshold builds its list by visiting its S_a subtree nodes.
        """
        _require_word(word)
        node = self._root
        path = [node]
        for i, char in enumerate(word):
            child = node.children.get(char)
            if child is None:
                child = node.add_child(char)
                self._node_count += 1
                event = "create"
            else:
                event = "visit"
            if trace is not None:
                trace.append((event, word[: i + 1]))
            path.append(child)
            node = child
        if node.word is not None:
            # A duplicate never creates nodes, so only the counters need protecting.
            if trace is not None:
                trace.append(("exists", word))
            return False
        node.word = word  # set first, so a cache built below already contains it
        node.frequency = frequency
        threshold = self._cache_threshold
        for visited in path:
            visited.prefix_count += 1
            if threshold is None:
                continue
            if visited.cache is not None:
                insort(visited.cache, word)
            elif visited.prefix_count >= threshold:
                visited.cache = _subtree_words(visited, None)
        if trace is not None:
            trace.append(("mark", word))
        return True

    def search(self, word: str, trace: Optional[Trace] = None) -> bool:
        """True only if `word` itself is stored. O(L)."""
        node = self.node_for(word, trace)
        return node is not None and node.word is not None

    def starts_with(self, prefix: str, trace: Optional[Trace] = None) -> bool:
        """True if any stored word begins with `prefix`. O(L)."""
        node = self.node_for(prefix, trace)
        # Only the root can exist with prefix_count == 0 (empty trie); pruning removes the rest.
        return node is not None and node.prefix_count > 0

    def delete(self, word: str, trace: Optional[Trace] = None) -> bool:
        """Remove `word` and prune dead nodes. O(L), plus O(log M_a + M_a) per cached ancestor a.

        Recursive, one frame per character: a stored word must be shorter than the
        interpreter's recursion limit (about 1,000). The application guarantees at most
        64 characters (validation.MAX_WORD_LENGTH); an absent word returns before recursing.
        """
        _require_word(word)
        if not self.search(word):
            if trace is not None:
                self.node_for(word, trace)
            return False
        self._delete(self._root, word, 0, trace)
        return True

    def _delete(self, node: TrieNode, word: str, depth: int, trace: Optional[Trace]) -> None:
        node.prefix_count -= 1
        cache = node.cache
        if cache is not None:
            if node.prefix_count < self._cache_drop:
                node.cache = None
            else:
                del cache[bisect_left(cache, word)]
        if depth == len(word):
            node.word = None
            node.frequency = 0
            if trace is not None:
                trace.append(("unmark", word))
            return
        char = word[depth]
        child = node.children[char]
        if trace is not None:
            trace.append(("visit", word[: depth + 1]))
        self._delete(child, word, depth + 1, trace)
        if child.prefix_count == 0:
            # No word remains below `child`; its own descendants were pruned on the way back up.
            del node.children[char]
            self._node_count -= 1
            if trace is not None:
                trace.append(("prune", word[: depth + 1]))

    # --- S06–S08: prefix queries ---------------------------------------------------

    def node_for(self, prefix: str, trace: Optional[Trace] = None) -> Optional[TrieNode]:
        """Node reached by walking `prefix` from the root, or None. O(L)."""
        if not isinstance(prefix, str):
            raise TypeError(f"expected str, got {type(prefix).__name__}")
        node = self._root
        for i, char in enumerate(prefix):
            node = node.children.get(char)
            if trace is not None:
                trace.append(("visit" if node is not None else "miss", prefix[: i + 1]))
            if node is None:
                return None
        return node

    def complete(self, prefix: str, limit: Optional[int] = None) -> List[str]:
        """All words starting with `prefix`, lexicographically.

        Cached node (I3): O(L + M) list copy, O(L + k) with `limit`. Otherwise DFS: O(L + S);
        with `limit` at most k·H nodes are popped (no subtree is empty) and O(k·H·σ) pushed.
        """
        _require_limit(limit)
        node = self.node_for(prefix)
        if node is None or limit == 0:
            return []
        if node.cache is not None:
            # Slicing always copies, so callers can never modify the stored list.
            return node.cache[:limit]
        return _subtree_words(node, limit)

    def count_prefix(self, prefix: str) -> int:
        """Number of stored words starting with `prefix`, without traversal. O(L)."""
        node = self.node_for(prefix)
        return 0 if node is None else node.prefix_count

    def top_k(self, prefix: str, k: int) -> List[Tuple[str, int]]:
        """The k most frequent completions, ties broken alphabetically. O(L + S + M log k)."""
        _require_limit(k)
        node = self.node_for(prefix)
        if node is None or k == 0:
            return []
        # nsmallest keeps a bounded heap of size k instead of sorting all M matches.
        best = heapq.nsmallest(k, _end_nodes(node), key=lambda n: (-n.frequency, n.word))
        return [(n.word, n.frequency) for n in best]

    def increment_frequency(self, word: str, amount: int = 1) -> int:
        """Add `amount` to a stored word's frequency and return the new value. O(L)."""
        node = self.node_for(word)
        if node is None or node.word is None:
            raise KeyError(word)
        node.frequency += amount
        return node.frequency

    def frequency(self, word: str) -> int:
        """Frequency of a stored word. O(L)."""
        node = self.node_for(word)
        if node is None or node.word is None:
            raise KeyError(word)
        return node.frequency


def _subtree_words(node: TrieNode, limit: Optional[int]) -> List[str]:
    """Words of a subtree in lexicographic order (iterative DFS), at most `limit`."""
    results: List[str] = []
    stack = [node]
    # Hot loop: bound methods and the leaf check measured ~23% faster on 235k words.
    pop, push, add = stack.pop, stack.extend, results.append
    while stack:
        current = pop()
        if current.word is not None:
            add(current.word)
            if limit is not None and len(results) == limit:
                break
        children = current.children
        if children:
            # Children are sorted (I1); pushing them reversed pops the smallest first.
            push(reversed(children.values()))
    return results


def _end_nodes(node: TrieNode) -> Iterator[TrieNode]:
    """Word-end nodes of a subtree in pre-order (iterative DFS)."""
    stack = [node]
    while stack:
        current = stack.pop()
        if current.word is not None:
            yield current
        stack.extend(reversed(current.children.values()))


def _require_word(word: str) -> None:
    if not isinstance(word, str):
        raise TypeError(f"expected str, got {type(word).__name__}")
    if not word:
        raise ValueError("word must be non-empty")


def _require_limit(limit: Optional[int]) -> None:
    if limit is not None and limit < 0:
        raise ValueError("limit must be non-negative")
