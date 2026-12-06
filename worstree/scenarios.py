"""Catalogue of the 16 functional scenarios (SPEC §2): single source for the API, UI and docs."""
from __future__ import annotations

from typing import NamedTuple, Tuple


class Scenario(NamedTuple):
    id: str
    title: str
    module: str
    structure: str
    algorithm: str
    time: str
    space: str
    endpoint: str


SCENARIOS: Tuple[Scenario, ...] = (
    Scenario("S01", "Insert", "core/trie.py", "Trie + hash map children", "Iterative walk, create missing nodes",
             "O(L) + O(log M_a + M_a) per cached ancestor (I3)", "O(L) new nodes; O(T) per new I3 list",
             "POST /api/words"),
    Scenario("S02", "Exact search", "core/trie.py", "Trie", "Iterative walk + end marker",
             "O(L)", "O(1)", "GET /api/search"),
    Scenario("S03", "Prefix check", "core/trie.py", "Trie", "Iterative walk",
             "O(L)", "O(1)", "GET /api/starts-with"),
    Scenario("S04", "Delete with pruning", "core/trie.py", "Trie", "Recursion, prune on unwind",
             "O(L) + O(log M_a + M_a) per cached ancestor (I3)", "O(L) call stack", "DELETE /api/words/{word}"),
    Scenario("S05", "Dictionary loading", "io/loader.py", "File stream → Trie", "Validate, normalise, deduplicate",
             "O(N log N + N·L); I3 lists appended in sorted order", "O(V) nodes + I3 lists",
             "POST /api/dictionary"),
    Scenario("S06", "Autocomplete (all results)", "core/trie.py", "Trie + explicit stack + sorted lists (I3)",
             "Iterative pre-order DFS; list copy on nodes with ≥ 500 words",
             "O(L + M) cached; O(L + S) otherwise; O(L + k·H·σ) with limit", "O(M + H·σ)", "GET /api/complete"),
    Scenario("S07", "Ranked autocomplete (top-k)", "core/trie.py", "Trie + binary heap", "DFS + heap selection",
             "O(L + S + M log k)", "O(k + H·σ)", "GET /api/top"),
    Scenario("S08", "Prefix counting", "core/trie.py", "Augmented Trie node", "Walk + stored counter",
             "O(L)", "O(1)", "GET /api/starts-with"),
    Scenario("S09", "Spelling suggestions", "algorithms/fuzzy.py", "Trie + DP rows", "Levenshtein DP with pruning",
             "O(S_v·L), S_v = visited nodes", "O(H·(σ + L))", "GET /api/fuzzy"),
    Scenario("S10", "Wildcard search", "algorithms/pattern.py", "Trie + memo set", "State-space DFS with memoization",
             "O(V·P + M log M)", "O(V·P)", "GET /api/pattern"),
    Scenario("S11", "Longest prefix match", "algorithms/matching.py", "Trie", "Single walk, remember last end",
             "O(min(n, H))", "O(1)", "GET /api/longest-prefix"),
    Scenario("S12", "Word segmentation", "algorithms/segmentation.py", "Trie + DP array", "Dynamic programming",
             "O(n·min(n, H))", "O(n)", "GET /api/segment"),
    Scenario("S13", "Tab extension", "algorithms/matching.py", "Trie", "Follow unbranched path",
             "O(L + E)", "O(E)", "GET /api/extend"),
    Scenario("S14", "Traversals (DFS / BFS)", "algorithms/traversal.py", "Call stack / FIFO queue",
             "Recursive DFS, BFS level order", "O(S)", "O(H) DFS, O(width) BFS", "GET /api/traverse"),
    Scenario("S15", "Structure statistics", "analysis/statistics.py", "Trie + queue", "Full BFS, getsizeof",
             "O(V)", "O(width)", "GET /api/stats"),
    Scenario("S16", "Benchmark vs alternatives", "benchmark/", "Hash set, sorted array, list",
             "Equivalent queries, seeded timing", "measured", "measured", "GET /api/benchmark"),
)
