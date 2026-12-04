# Worstree — Specification (Spec-Driven Development)

This is the contract the implementation is built against. Every requirement
has an ID, and the tests cite those IDs, so each rule can be traced from
spec to test to code.

## 0. Notation

| Symbol | Meaning |
|--------|---------|
| `N` | number of stored words |
| `L` | length of the queried word or prefix |
| `S` | number of trie nodes in the subtree below the prefix node |
| `M` | number of words returned (matches) |
| `k` | requested result count (`limit` / top-k) |
| `H` | trie height (length of the longest word) |
| `P` | length of a wildcard pattern |
| `σ` | alphabet size, i.e. the maximum number of children of a node (≈ 26–40) |
| `T` | I3 cache threshold (words below a node); `M_a` = words in the cached list of ancestor `a` |

Dictionary operations on node children are O(1) on average (hash map) and O(σ) in the worst case.

## 1. Core — `worstree.core.Trie`

Each node stores `children` (a `dict`, char → node), the stored `word` (or
`None` if the node is not a word end), `frequency`, and `prefix_count`
(the number of words in the node's subtree).

**Invariant I1 — ordered children.** The keys of every `children` dict are
kept in ascending code-point order. Out-of-order inserts re-sort that single
dict (O(σ log σ), rare). As a result, traversals produce lexicographic
output with **no sorting at query time**, so ordering cost moves from reads
(frequent) to writes (rare).

**Invariant I2 — counters.** `len(trie)` and `node_count` are exact, and for
every node, `prefix_count` = number of stored words in its subtree.

**Invariant I3 — sorted word lists on large nodes (K1).** With `cache_threshold`
T (default 500; `None` disables it), every node with `prefix_count ≥ T` holds
`cache`, the sorted list of all words in its subtree, and every non-empty `cache`
equals that list exactly. A list is built when a node reaches T and dropped when
it falls below T // 2; the gap (hysteresis) prevents rebuilding it on every
insert/delete at the boundary. Insert and delete keep the lists exact with
`bisect.insort` / `bisect_left` + `del`. `complete` returns a slice, which is a
copy, so a caller can never modify a stored list. This is a deliberate
time–space trade-off: on 234k words, about 250 lists (+6.35 MiB) plus the `cache`
slot on every node (+5.79 MiB), +12.14 MiB in total, in exchange for answering
large prefixes with one list copy (measured in PERF-5).

| ID | Operation | Contract | Time | Extra space |
|----|-----------|----------|------|-------------|
| TRIE-1 | `insert(word) -> bool` | `True` if new; `False` if already present (no change). | O(L) avg, plus O(σ log σ) per out-of-order branch, plus O(log M_a + M_a) per cached ancestor a (I3) | O(L) new nodes worst case |
| TRIE-2 | `search(word) -> bool` | `True` only for stored words, never for mere prefixes. | O(L) | O(1) |
| TRIE-3 | `starts_with(prefix) -> bool` | `True` iff some stored word begins with `prefix`. In an empty trie, `""` also returns `False`. | O(L) | O(1) |
| TRIE-4 | `delete(word) -> bool` | `False` if absent. Prunes nodes that no longer lead to any word; words sharing the prefix stay intact. Recursive. | O(L), plus O(log M_a + M_a) per cached ancestor a (I3) | O(L) call stack |
| TRIE-5 | `complete(prefix, limit=None) -> list[str]` | All words with `prefix`, in lexicographic order. A cached node (I3) returns a copy of its list; otherwise an iterative DFS with an explicit stack. With `limit`, stops after `limit` words. | Cached: O(L + M) (one C-level copy). Uncached: O(L + S) with M < T, or O(L + k·H) with a limit | O(M + S_frontier) |
| TRIE-6 | `count_prefix(prefix) -> int` | Number of words with `prefix`, without traversal. | O(L) | O(1) |
| TRIE-7 | `top_k(prefix, k) -> list[(word, frequency)]` | The `k` most frequent completions; ties broken lexicographically. Must visit the whole subtree, so it carries **no** sub-millisecond guarantee. | O(L + S + M log k) | O(k + H) |
| TRIE-8 | `increment_frequency(word, amount=1) -> int` | Returns the new frequency; `KeyError` if the word is absent. | O(L) | O(1) |
| TRIE-9 | Input contract | Non-`str` input raises `TypeError`; an empty word raises `ValueError`. The core is case-sensitive and does no normalisation (see SYS-7). | — | — |

## 2. Scenario catalogue (S01–S16)

| ID | Scenario | Module | Time |
|----|----------|--------|------|
| S01 | Insert | `core/trie.py` | O(L) |
| S02 | Exact search | `core/trie.py` | O(L) |
| S03 | Prefix check `starts_with` | `core/trie.py` | O(L) |
| S04 | Delete with recursive pruning | `core/trie.py` | O(L) |
| S05 | Dictionary file loading and validation | `io/loader.py` | O(N·L) |
| S06 | Complete autocomplete (all results; sorted-list copy on nodes with ≥ T words (I3), iterative DFS otherwise) | `core/trie.py` | O(L + M) cached, O(L + S) otherwise |
| S07 | Ranked autocomplete, top-k (binary heap, learned frequencies) | `core/trie.py` | O(L + S + M log k) |
| S08 | Prefix counting (augmented nodes) | `core/trie.py` | O(L) |
| S09 | Spelling suggestions, Levenshtein ≤ d with pruning | `algorithms/fuzzy.py` | O(S_v · L) |
| S10 | Wildcard search `?` / `*` with memoization | `algorithms/pattern.py` | O(T · P) |
| S11 | Longest prefix match | `algorithms/matching.py` | O(min(L, H)) |
| S12 | Word segmentation (DP + Trie) | `algorithms/segmentation.py` | O(n · min(n, H)) |
| S13 | Tab extension (longest unambiguous extension) | `algorithms/matching.py` | O(L + E) |
| S14 | Traversals: recursive DFS, BFS levels, subtree export | `algorithms/traversal.py` | O(S) |
| S15 | Structure statistics and memory | `analysis/statistics.py` | O(T) |
| S16 | Benchmark against hash set, sorted array and linear list | `benchmark/` | measured |

Here `S_v` = nodes visited before pruning, `T` = total number of trie nodes,
`E` = length of the extension, and `n` = length of the text.

- **S05-R1** A line is `word` or `word<TAB>frequency`. Blank lines and `#` comments are ignored.
- **S05-R2** Invalid lines and duplicates are counted and reported, never silently accepted.
- **S07-R1** Selecting a completion raises its frequency by 1 in memory and in SQLite. The change survives a restart. Frequencies start at 0 or at the value given in the file; none are invented.
- **S09-R1** Returns `(word, distance)` pairs with distance ≤ d (0 ≤ d ≤ 3), sorted by distance, then word. A subtree is pruned once its DP row minimum exceeds d.
- **S10-R1** `?` matches exactly one character and `*` matches any sequence, including the empty one. Visited `(node, pattern index)` states are memoized. The result is sorted and unique, with the total count reported and the output capped by `limit`.
- **S11-R1** Returns the longest stored word that is a prefix of the text, or `None`.
- **S12-R1** Splits text into stored words using the fewest words; returns `None` when no split exists.
- **S13-R1** Extends the prefix while the path is unambiguous (one child, not a word end).
- **S14-R1** Recursive DFS output equals `Trie.complete` output. BFS returns nodes grouped by depth. Subtree export is bounded by depth and node count; with the same `depth`, DFS and BFS visit exactly the exported nodes.
- **S16-R1** All structures answer equivalent queries (same result lists, verified before timing). Timings use `perf_counter_ns` with a fixed seed and report the median, p95, p99 and the percentage under 1 ms, with the machine and Python version recorded.

## 3. Performance

- **PERF-1** Measured separately: the prefix walk (O(L)), the result collection (DFS, O(S)), the end-to-end call, CLI output time and HTTP round-trip time.
- **PERF-2** Latency is reported against prefix length, result count `M`, dataset size `N`, and with or without a limit.
- **PERF-3** The ordering cost (I1) is quantified with an ablation against sorting children at query time.
- **PERF-4** No latency figure is claimed unless it was measured. When a case misses 1 ms, the cause is analysed and documented.
- **PERF-5** K1 (I3) is evaluated before vs after in a single run (same words, prefixes, seed and machine): all-results and limit-10 latency, insert and delete cost, and tracemalloc memory. Command: `worstree bench --cache-only`. Limit 10 (the first 10 words alphabetically) is reported separately from ranked Top-k (TRIE-7), which K1 does not change.

## 4. Supporting components

| ID | Contract |
|----|----------|
| SYS-1 | `WorstreeEngine.instance()` is a thread-safe, lazily created singleton (double-checked locking). `reset_instance()` exists for tests. The scope is one Python process: the CLI and the API server, run as separate processes, each own an instance and share state only through SQLite. A change made by one process reaches another only when that process restarts or reloads the dictionary (SYS-4, SYS-6); there is no live cross-process synchronisation. |
| SYS-2 | `ReadWriteLock`: many readers or one writer; a waiting writer blocks new readers (no writer starvation). A response that combines several values (results and total, matches and node count) reads all of them under one read lock, so they always describe the same state. |
| SYS-3 | Mutations are write-ahead: the SQLite transaction commits first, then the Trie changes under the write lock. A failed commit leaves the Trie untouched. |
| SYS-4 | A dictionary reload builds a new Trie outside the lock and swaps the reference under the write lock. |
| SYS-5 | HTTP: JSON responses. Invalid input → 400, unknown route → 404, wrong method → 405. |
| SYS-6 | Persisted insertions, deletions and frequencies are replayed on top of the dictionary at start-up. |
| SYS-7 | Normalisation policy: Unicode NFC, then `str.lower()`, then trim. A valid word has 1–64 characters: Unicode letters, optionally joined by single internal `-` or `'`. Ordering is by code point, so `ç` and `ë` sort after `z`; this is a documented limitation. Every external input (CLI, HTTP, file) passes through `worstree.validation`. |
