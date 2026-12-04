"""S11 — longest prefix match; S13 — Tab extension (longest unambiguous extension)."""
from __future__ import annotations

from typing import List, Optional

from ..core import Trie


def longest_prefix_match(trie: Trie, text: str) -> Optional[str]:
    """Longest stored word that is a prefix of `text`. O(min(len(text), H)).

    The same walk resolves routing tables (longest matching network prefix)
    and greedy tokenisers.
    """
    node, best = trie.root, None
    for char in text:
        node = node.children.get(char)
        if node is None:
            break
        if node.word is not None:
            best = node.word
    return best


def tab_extension(trie: Trie, prefix: str) -> Optional[str]:
    """Extend `prefix` while exactly one continuation exists, like Tab in a shell.

    Stops at a word end or at a branch. Returns None if no word has `prefix`.
    O(L + E) for an extension of length E.
    """
    node = trie.node_for(prefix)
    if node is None or node.prefix_count == 0:
        return None
    extension: List[str] = []
    while node.word is None and len(node.children) == 1:
        (char, node), = node.children.items()
        extension.append(char)
    return prefix + "".join(extension)
