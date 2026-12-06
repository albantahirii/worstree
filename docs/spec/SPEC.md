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
| `V` | total number of trie nodes |
| `M` | number of words returned (matches) |
| `k` | requested result count (`limit` / top-k) |
| `H` | trie height (length of the longest word) |
| `P` | length of a wildcard pattern |
| `σ` | alphabet size, i.e. the maximum number of children of a node (≈ 26–40) |
| `T` | I3 cache threshold (words below a node, default 500) |
| `M_a`, `S_a`, `h_a` | for a cached ancestor `a`: words in its list, nodes in its subtree, height of its subtree |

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
time–space trade-off: on 234k words, 249 lists after a fresh load (+6.35 MiB) plus the `cache`
slot on every node (+5.79 MiB), +12.14 MiB in total, in exchange for answering
large prefixes with one list copy (measured in PERF-5).

**Cost of keeping I3 exact.** `a` ranges over the cached ancestors on the word's path
(at most L + 1 nodes).

- *Update:* `insort` (insert) or `bisect_left` + `del` (delete) costs O(log M_a) string
  comparisons plus a shift of up to M_a references (a C-level `memmove`). The root list holds
  all N words, so one mutation can shift O(N) references. This is why the insert median rose
  from 4.54 to 66.79 µs and the delete median from 6.12 to 38.92 µs (PERF-5).
- *Creation:* when a node reaches T words, its list is built by a DFS over its whole subtree:
  O(S_a) node visits, not O(T). At that moment S_a ≤ 1 + T·h_a, because every node lies on the
  path of at least one of the T words. On the full English dictionary, the subtrees of cached nodes
  hold 2.6–5.1 nodes per word. Extra space is O(T) for the list and O(σ·h_a) for the stack.
  Several ancestors can reach T in the same insert, and each pays its own S_a.
- *Threshold transitions:* a list is released when its node falls below T // 2 (O(M_a)
  reference releases). A node can rebuild only after at least T/2 further inserts below it,
  so creation costs amortised O(S_a / (T/2)) = O(h_a) per insert below that node.
- *Space:* every word is referenced once per cached ancestor: Σ M_a references (769,840
  after a fresh load).
- *Loading (S05):* words are inserted in sorted order, so each new word is the largest so
  far. `insort` therefore appends without shifting, and new children arrive in order
  (no I1 re-sort).

| ID | Operation | Contract | Time | Extra space |
|----|-----------|----------|------|-------------|
| TRIE-1 | `insert(word) -> bool` | `True` if new; `False` if already present (no change). | O(L) avg walk + at most one O(σ log σ) re-sort (I1: only the node where the new branch starts can receive an out-of-order child) + O(log M_a + M_a) per cached ancestor a (I3) + O(S_a) for each ancestor that reaches T (amortised O(h_a)) | O(L) new nodes and path; one reference per cached ancestor; O(T) for a new list |
| TRIE-2 | `search(word) -> bool` | `True` only for stored words, never for mere prefixes. | O(L) | O(1) |
| TRIE-3 | `starts_with(prefix) -> bool` | `True` iff some stored word begins with `prefix`. In an empty trie, `""` also returns `False`. | O(L) | O(1) |
| TRIE-4 | `delete(word) -> bool` | `False` if absent. Prunes nodes that no longer lead to any word; words sharing the prefix stay intact. Recursive, one frame per character. **Precondition:** a stored word is shorter than the interpreter's recursion limit (about 1,000), otherwise `RecursionError`. The application guarantees at most 64 characters (SYS-7). An absent word returns `False` before recursing. | O(L) membership check + O(L) recursive walk + O(log M_a + M_a) per cached ancestor a (I3; a list that falls below T // 2 is released in O(M_a)) | O(L) call stack |
| TRIE-5 | `complete(prefix, limit=None) -> list[str]` | All words with `prefix`, in lexicographic order. A cached node (I3) returns a copy of its list; otherwise an iterative DFS with an explicit stack. With `limit`, stops after `limit` words. `limit` is `None` (all words) or ≥ 0, and `0` returns `[]`. The CLI and API accept only `limit` ≥ 1. | Cached: O(L + M), or O(L + k) with a limit (one C-level slice). Uncached (M < T by I3): O(L + S). With a limit, at most k·H nodes are popped (no subtree is empty, I2) and O(k·H·σ) are pushed. | O(M) result + O(H·σ) stack |
| TRIE-6 | `count_prefix(prefix) -> int` | Number of words with `prefix`, without traversal. | O(L) | O(1) |
| TRIE-7 | `top_k(prefix, k) -> list[(word, frequency)]` | The `k` most frequent completions; ties broken lexicographically. Must visit the whole subtree, so it carries **no** sub-millisecond guarantee. | O(L + S + M log k) | O(k + H·σ) |
| TRIE-8 | `increment_frequency(word, amount=1) -> int` | Returns the new frequency; `KeyError` if the word is absent. | O(L) | O(1) |
| TRIE-9 | Input contract | Non-`str` input raises `TypeError`; an empty word raises `ValueError`. The core is case-sensitive and does no normalisation (see SYS-7). | — | — |

## 2. Scenario catalogue (S01–S16)

| ID | Scenario | Module | Time |
|----|----------|--------|------|
| S01 | Insert | `core/trie.py` | O(L) + I3 upkeep: O(log M_a + M_a) per cached ancestor (TRIE-1) |
| S02 | Exact search | `core/trie.py` | O(L) |
| S03 | Prefix check `starts_with` | `core/trie.py` | O(L) |
| S04 | Delete with recursive pruning | `core/trie.py` | O(L) + I3 upkeep: O(log M_a + M_a) per cached ancestor (TRIE-4) |
| S05 | Dictionary file loading and validation | `io/loader.py` | O(N log N) sort comparisons + O(N·L) walks; I3 updates are appends, plus one O(S_a) build per list |
| S06 | Complete autocomplete (all results; sorted-list copy on nodes with ≥ T words (I3), iterative DFS otherwise) | `core/trie.py` | O(L + M) cached, O(L + S) otherwise; with a limit O(L + k) cached, O(L + k·H·σ) otherwise |
| S07 | Ranked autocomplete, top-k (binary heap, learned frequencies) | `core/trie.py` | O(L + S + M log k) |
| S08 | Prefix counting (augmented nodes) | `core/trie.py` | O(L) |
| S09 | Spelling suggestions, Levenshtein ≤ d with pruning | `algorithms/fuzzy.py` | O(S_v · L) |
| S10 | Wildcard search `?` / `*` with memoization | `algorithms/pattern.py` | O(V · P) |
| S11 | Longest prefix match | `algorithms/matching.py` | O(min(L, H)) |
| S12 | Word segmentation (DP + Trie) | `algorithms/segmentation.py` | O(n · min(n, H)) |
| S13 | Tab extension (longest unambiguous extension) | `algorithms/matching.py` | O(L + E) |
| S14 | Traversals: recursive DFS, BFS levels, subtree export | `algorithms/traversal.py` | O(S) |
| S15 | Structure statistics and memory | `analysis/statistics.py` | O(V) |
| S16 | Benchmark against hash set, sorted array and linear list | `benchmark/` | measured |

Here `S_v` = nodes visited before pruning, `E` = length of the extension, and `n` = length of the text.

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
- **PERF-6** The default dictionary is `english_50k.txt`, a seeded uniform sample of the full dictionary. Cost of `complete` (TRIE-5): a prefix whose node holds an I3 list costs O(L + M). That is output-sensitive and grows with M, so with N; it is largest for the empty and one-letter prefixes. Otherwise M < T, and the DFS costs O(L + S) with S ≤ 1 + M·h < 1 + T·h, independent of N. Measured on natural-language data, the slowest prefixes are DFS cases just below T (263–284 µs at 50k), and the largest copy is the empty prefix (92 µs at 50k, 0.77 ms at 234k). These are empirical results under the PERF-4 conditions, not a guarantee: the 1 + T·h bound is loose, and an adversarial word list could exceed 1 ms. The full 234,456-word dictionary is the scalability benchmark (`--dictionary english_web2.txt`).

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
