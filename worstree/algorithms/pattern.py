"""S10 — wildcard search: `?` matches one character, `*` matches any sequence."""
from __future__ import annotations

from typing import List, Optional, Set, Tuple

from ..core import Trie


def wildcard_search(trie: Trie, pattern: str, limit: Optional[int] = None) -> Tuple[List[str], int]:
    """Return (first `limit` matches in lexicographic order, total match count).

    The search explores states (node, pattern index). Each state is expanded at
    most once (memoization), which turns the exponential backtracking of `*` into
    O(T·P) states for T reachable nodes and pattern length P.
    """
    pattern = _collapse_stars(pattern)
    matches: Set[str] = set()
    seen: Set[Tuple[int, int]] = set()
    stack = [(trie.root, 0)]
    end = len(pattern)
    while stack:
        node, i = stack.pop()
        state = (id(node), i)  # nodes stay alive during the search, so id() is a stable key
        if state in seen:
            continue
        seen.add(state)
        if i == end:
            if node.word is not None:
                matches.add(node.word)
            continue
        symbol = pattern[i]
        if symbol == "*":
            stack.append((node, i + 1))  # `*` matches the empty sequence
            stack.extend((child, i) for child in node.children.values())  # or consumes one char
        elif symbol == "?":
            stack.extend((child, i + 1) for child in node.children.values())
        else:
            child = node.children.get(symbol)
            if child is not None:
                stack.append((child, i + 1))
    ordered = sorted(matches)
    return (ordered if limit is None else ordered[:limit]), len(ordered)


def _collapse_stars(pattern: str) -> str:
    # "a**b" == "a*b": collapsing keeps P minimal without changing the language matched.
    out: List[str] = []
    for symbol in pattern:
        if not (symbol == "*" and out and out[-1] == "*"):
            out.append(symbol)
    return "".join(out)
