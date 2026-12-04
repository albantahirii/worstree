"""Trie-based algorithms for scenarios S09–S14."""
from .fuzzy import FuzzyResult, fuzzy_search
from .matching import longest_prefix_match, tab_extension
from .pattern import wildcard_search
from .segmentation import segment
from .traversal import bfs_order, complete_recursive, dfs_order, export_subtree

__all__ = [
    "FuzzyResult", "fuzzy_search", "longest_prefix_match", "tab_extension", "wildcard_search",
    "segment", "bfs_order", "complete_recursive", "dfs_order", "export_subtree",
]
