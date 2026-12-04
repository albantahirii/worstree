"""S14 — traversals: recursive DFS, BFS level order and bounded subtree export."""
from __future__ import annotations

from collections import deque
from typing import Any, Dict, List, Optional

from ..core import Trie, TrieNode


def complete_recursive(trie: Trie, prefix: str, limit: Optional[int] = None) -> List[str]:
    """Recursive counterpart of `Trie.complete`; same output (S14-R1).

    Uses the call stack (depth ≤ H) instead of an explicit stack.
    """
    node = trie.node_for(prefix)
    results: List[str] = []
    if node is not None and limit != 0:
        _collect(node, results, limit)
    return results


def _collect(node: TrieNode, results: List[str], limit: Optional[int]) -> bool:
    """Pre-order DFS; returns True once `limit` is reached so callers unwind early."""
    if node.word is not None:
        results.append(node.word)
        if limit is not None and len(results) == limit:
            return True
    for child in node.children.values():
        if _collect(child, results, limit):
            return True
    return False


def dfs_order(trie: Trie, prefix: str, max_nodes: int, max_depth: Optional[int] = None) -> List[Dict[str, Any]]:
    """Node visit order of a recursive pre-order DFS below `prefix` (for visualisation).

    `max_depth` stops descending at that depth below `prefix`, matching `export_subtree`.
    """
    start = trie.node_for(prefix)
    order: List[Dict[str, Any]] = []

    def visit(node: TrieNode, path: str, depth: int) -> None:
        if len(order) == max_nodes:
            return
        order.append({"path": path, "depth": depth, "is_end": node.is_end})
        if depth == max_depth:
            return
        for char, child in node.children.items():
            visit(child, path + char, depth + 1)

    if start is not None:
        visit(start, prefix, 0)
    return order


def bfs_order(trie: Trie, prefix: str, max_nodes: int, max_depth: Optional[int] = None) -> List[Dict[str, Any]]:
    """Node visit order of a BFS (FIFO queue) below `prefix`, i.e. level by level, down to `max_depth`."""
    start = trie.node_for(prefix)
    order: List[Dict[str, Any]] = []
    if start is None:
        return order
    queue = deque([(start, prefix, 0)])
    while queue and len(order) < max_nodes:
        node, path, depth = queue.popleft()
        order.append({"path": path, "depth": depth, "is_end": node.is_end})
        if depth != max_depth:
            queue.extend((child, path + char, depth + 1) for char, child in node.children.items())
    return order


def export_subtree(trie: Trie, prefix: str, max_depth: int, max_nodes: int) -> Optional[Dict[str, Any]]:
    """Nested JSON-ready view of the subtree below `prefix`, filled breadth-first.

    Breadth-first filling keeps the view balanced when the node budget runs out;
    `hidden` reports how many children were cut off at each node.
    """
    start = trie.node_for(prefix)
    if start is None:
        return None
    root = _view(start, prefix)
    budget = max_nodes - 1
    queue = deque([(start, root, 0)])
    while queue:
        node, view, depth = queue.popleft()
        for char, child in node.children.items():
            if depth == max_depth or budget == 0:
                view["hidden"] += 1
                continue
            budget -= 1
            child_view = _view(child, view["path"] + char)
            view["children"].append(child_view)
            queue.append((child, child_view, depth + 1))
    return root


def _view(node: TrieNode, path: str) -> Dict[str, Any]:
    return {
        "char": path[-1:] or "·",
        "path": path,
        "is_end": node.is_end,
        "count": node.prefix_count,
        "children": [],
        "hidden": 0,
    }
