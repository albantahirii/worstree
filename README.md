# Worstree

A Trie (prefix tree) engine in Python with an autocomplete CLI. It returns every completion of a
typed prefix, and its algorithm time stayed under 1 ms on the measured dictionaries. Around the core it adds 16
Trie-based scenarios, benchmarks against other data structures, an HTTP API, and a React interface
that shows each operation as the Python engine actually ran it.

![Python ≥ 3.9](https://img.shields.io/badge/python-%E2%89%A5%203.9-3d6f6a)
![Runtime dependencies: none](https://img.shields.io/badge/runtime%20dependencies-none-3d6f6a)
![Tests: 52](https://img.shields.io/badge/tests-52-3d6f6a)

Master's project · Data Structures & Algorithms · Contracts and invariants: [`docs/spec/SPEC.md`](docs/spec/SPEC.md)

---

## Project requirements

> Trie class with insert, search, starts_with, and delete. Build an autocomplete CLI: load a dictionary file, then return all completions for a typed prefix in under 1 ms.

| Requirement | Where it is met |
|---|---|
| `Trie` with `insert`, `search`, `starts_with`, `delete` | [`worstree/core/trie.py`](worstree/core/trie.py) (S01–S04) |
| Load a dictionary file | [`worstree/io/loader.py`](worstree/io/loader.py) (S05): streams, validates, normalises and deduplicates the file |
| Autocomplete CLI that returns **all** completions | [`worstree/cli/main.py`](worstree/cli/main.py): interactive REPL and the one-shot `complete` command (S06) |
| Under 1 ms | Measured as algorithm time. See [Performance](#performance-and-benchmarks) for the method, the results and the limits of the claim |

## Project overview

The `Trie` class does the main work. The rest of the project is built around it:

- **Augmented Trie.**
  - Children are kept in sorted order (invariant I1), so results come out alphabetically without
    sorting at query time.
  - Every node stores how many words its subtree contains (I2), so prefix counting is O(L).
  - Nodes with at least T = 500 words keep a sorted copy of their subtree's words (I3). A large
    prefix is then answered with one list copy instead of a traversal.
- **16 scenarios (S01–S16).**
  - The basic operations, autocomplete, ranked top-k and prefix counting.
  - Levenshtein spelling suggestions, wildcard search, longest-prefix match, word segmentation,
    Tab extension, DFS/BFS traversals and structure statistics.
  - Benchmarks against a hash set, a sorted array and a plain list.
- **Engine.**
  - A single `WorstreeEngine` façade holds the one Trie of the process.
  - A readers–writer lock protects it.
  - Every mutation and selection frequency is written to SQLite (WAL mode) first, then replayed
    when the dictionary loads.
- **Two front ends.**
  - The Python CLI, which is the required deliverable.
  - A standard-library HTTP API serving a React interface. The interface has no Trie logic: every
    number and node it shows comes from the Python engine.

## Application preview

![Trie explorer: BFS of the subtree under "word", paused at step 17 of 39](docs/figures/ui-03-explorer-bfs.jpg)

*Trie explorer (S14), BFS of the subtree under “word”, five levels deep, paused at step 17 of 39.*

- The tree on screen is the view returned by `GET /api/tree`: 39 nodes, under the 90-node display
  limit. Two nodes have children that were not drawn; their `+1` badges count them.
- The order panel underneath is the order returned by `GET /api/traverse`: 39 nodes, 9 of them word
  ends, computed by Python in 97.8 µs.
- Both counters read 0: no returned node is missing from the drawing, and nothing is drawn that
  Python did not return.
- Double rings mark word ends.

<details>
<summary><b>More screenshots</b>: autocomplete, insert and delete traces, ranked results, algorithms, statistics, benchmarks, scenario catalogue</summary>

<br>

![Autocomplete for the prefix "photo"](docs/figures/ui-01-autocomplete.jpg)

*Autocomplete (S06), prefix “photo”.*
- The Trie returned 66 of 66 completions.
- Python algorithm time: 279.9 µs. Browser round trip: 4.0 ms. The two are shown separately because
  the round trip adds HTTP, JSON and rendering.
- Both values come from a single interactive call with the garbage collector on, not from the
  benchmark.

![Inserting "worstree" with its execution trace](docs/figures/ui-02-explorer-insert.jpg)

*Insert (S01) of “worstree”.*
- The trace has 9 steps: five `visit` steps along w‑o‑r‑s‑t, three `create` steps, and `mark` on the
  last node.
- The tree view is rooted at “wors”, with the three new nodes highlighted.
- The header shows 50,001 words and 227,594 nodes after the insert.

![Deleting "worstree" with pruning](docs/figures/ui-04-explorer-delete.jpg)

*Delete with pruning (S04) of the same word.*
- The trace has 12 steps: eight `visit` steps, then `unmark`, then three `prune` steps on the way
  back up the recursion.
- Pruning stops at “worst” because that node is itself a word.

![Ranked top-10 completions for "photo" after real selections](docs/figures/ui-05-ranked.jpg)

*Ranked autocomplete (S07), top 10 for “photo”, ordered by learned frequency.*
- The frequencies come from real selections in the UI: photographer ×3, photosynthetic ×2,
  photocopy ×1.
- Each selection is persisted in SQLite before it changes the in-memory count.

![Spelling, wildcard, longest-prefix and segmentation results](docs/figures/ui-06-algorithms.jpg)

*Algorithms S09–S12.*
- **Levenshtein suggestions (S09):** “computr” with d ≤ 2 visits 8,851 nodes (96.1 % of 227,591
  pruned) and returns computer (1), compete (2), compote (2).
- **Wildcard (S10):** `*scope` gives 51 matches.
- **Longest stored prefix (S11):** for “computerization” it is “computer”.
- **Segmentation (S12):** “goodwaterhouse” splits into good · water · house.

![Dictionary loading and structure statistics](docs/figures/ui-07-dictionary-memory.jpg)

*Dictionary loading (S05) and structure statistics (S15) for the default dictionary.*
- Size: 50,000 words, 227,591 nodes, height 24.
- Prefix sharing saves 52.5 % of the characters.
- Memory (`sys.getsizeof`): 62.8 MiB for the Trie, against 4.8 MiB for the same words in a hash set.
  The 45 I3 lists account for 1.0 MiB of the Trie figure.
- The chart shows the number of nodes at each depth.

![Benchmark view with the K1 time–space trade-off](docs/figures/ui-08-benchmarks.jpg)

*Benchmarks (S16): the saved report of the full 234,456-word run.*
- K1 card: the share of prefixes under 1 ms goes from 72.8 % to 100 %, and p99 from 16.59 ms to
  299.2 µs. In exchange, inserts and deletes cost more and memory grows by +6.35 MiB for the lists.
- The table below the card is the baseline before K1.

![Scenario catalogue S01–S16](docs/figures/ui-09-scenarios.jpg)

*Scenario catalogue.* The UI loads it from `GET /api/scenarios`, which serves the same
[`worstree/scenarios.py`](worstree/scenarios.py) source used for the table in this README.

</details>

**The CLI.** This is a real REPL session on the default dictionary, run against a temporary database:

![Interactive CLI session](docs/figures/cli-repl-session.png)

## Architecture

```mermaid
flowchart TB
    CLI["CLI<br/>argparse + REPL"]
    UI["React UI<br/>(presentation only)"]
    API["HTTP API<br/>stdlib ThreadingHTTPServer"]
    ENG["WorstreeEngine<br/>singleton façade"]
    LOCK["ReadWriteLock<br/>writer preference"]
    DB[("SQLite, WAL<br/>mutations · frequencies · query log")]
    LOAD["Loader<br/>validate · normalise · deduplicate"]
    TRIE["Trie / TrieNode<br/>I1 ordered children · I2 prefix_count · I3 word lists"]
    ALG["Algorithms<br/>fuzzy · pattern · matching · segmentation · traversal"]
    STATS["Statistics"]

    UI -- "JSON over HTTP" --> API
    CLI --> ENG
    API --> ENG
    ENG --> LOCK
    ENG --> DB
    ENG --> LOAD
    LOAD --> TRIE
    ENG --> TRIE
    ENG --> ALG
    ENG --> STATS
    ALG --> TRIE
    STATS --> TRIE
```

**Dependency rule:** `core` ← `algorithms` / `analysis` ← `engine` ← `cli` / `api`.
- The core knows nothing about I/O, databases or HTTP, and the frontend contains no Trie logic.
- `benchmark` sits at the top as a measurement tool. It times the core directly. It also imports the
  CLI's formatter and the HTTP server on purpose, because terminal output and the HTTP round trip
  are two of the costs it measures.

**Engine details:**
- **Reads** run under the shared lock. Only the algorithm call is timed; logging happens after the
  lock is released.
- **Writes** take the exclusive lock. Each one is stored in SQLite before it changes the Trie, so a
  reload replays exactly what was committed.

## Core data structure

An illustrative Trie holding the four words *car*, *card*, *care* and *cat*. Each node shows its
prefix and `prefix_count` (I2). Double circles are word ends; a node's `word` field doubles as its
end marker.

```mermaid
flowchart TB
    R(("root · 4")) -->|c| C(("c · 4"))
    C -->|a| CA(("ca · 4"))
    CA -->|r| CAR((("car · 3")))
    CA -->|t| CAT((("cat · 1")))
    CAR -->|d| CARD((("card · 1")))
    CAR -->|e| CARE((("care · 1")))
```

```python
class TrieNode:
    __slots__ = ("children", "word", "frequency", "prefix_count", "cache")
    # children: dict char → TrieNode, kept in ascending key order (I1)
    # word: the stored word, or None (end-of-word marker)
    # prefix_count: words in this subtree (I2); cache: sorted subtree words when ≥ T (I3)
```

| Operation | What it does | Cost |
|---|---|---|
| `insert(w)` | Walks w and creates the missing nodes. Increments `prefix_count` along the path and sets `word` on the last node. Every cached ancestor gets the new word through a binary-search insertion. A node that reaches T words builds its list | O(L) plus I3 maintenance |
| `search(w)` | Walks w. True only if the last node is a word end | O(L) |
| `starts_with(p)` | Walks p. True if the node exists and its subtree holds at least one word | O(L) |
| `delete(w)` | Recursive. Clears the end marker, decrements counters, and on the way back up prunes every child whose `prefix_count` is 0. In the example, deleting *card* removes the `d` node and stops at *car*; deleting *car* only clears its marker, because *card* and *care* still need the node | O(L) plus I3 maintenance |
| `complete(p, limit)` | Walks p. If the node has an I3 list, returns a slice copy. Otherwise runs an iterative pre-order DFS with an explicit stack. Thanks to I1 the output is already alphabetical | O(L+M) cached, O(L+S) otherwise |
| `count_prefix(p)` | Walks p and reads `prefix_count`, with no traversal | O(L) |

I3 uses hysteresis: a list is created when a node reaches 500 words and dropped only when the node
falls below 250. A node near the threshold therefore doesn't rebuild and discard its list on every
insert and delete.

## Functional scenarios

The table below is generated from the catalogue in [`worstree/scenarios.py`](worstree/scenarios.py),
which also serves `GET /api/scenarios`.

| ID | Scenario | Structure | Algorithm | Time | Space | Endpoint |
|---|---|---|---|---|---|---|
| S01 | Insert | Trie + hash map children | Iterative walk, create missing nodes | O(L) + O(log M_a + M_a) per cached ancestor (I3) | O(L) new nodes; O(T) per new I3 list | `POST /api/words` |
| S02 | Exact search | Trie | Iterative walk + end marker | O(L) | O(1) | `GET /api/search` |
| S03 | Prefix check | Trie | Iterative walk | O(L) | O(1) | `GET /api/starts-with` |
| S04 | Delete with pruning | Trie | Recursion, prune on unwind | O(L) + O(log M_a + M_a) per cached ancestor (I3) | O(L) call stack | `DELETE /api/words/{word}` |
| S05 | Dictionary loading | File stream → Trie | Validate, normalise, deduplicate | O(N log N + N·L); I3 lists appended in sorted order | O(V) nodes + I3 lists | `POST /api/dictionary` |
| S06 | Autocomplete (all results) | Trie + explicit stack + sorted lists (I3) | Iterative pre-order DFS; list copy on nodes with ≥ 500 words | O(L + M) cached; O(L + S) otherwise; O(L + k·H·σ) with limit | O(M + H·σ) | `GET /api/complete` |
| S07 | Ranked autocomplete (top-k) | Trie + binary heap | DFS + heap selection | O(L + S + M log k) | O(k + H·σ) | `GET /api/top` |
| S08 | Prefix counting | Augmented Trie node | Walk + stored counter | O(L) | O(1) | `GET /api/starts-with` |
| S09 | Spelling suggestions | Trie + DP rows | Levenshtein DP with pruning | O(S_v·L) | O(H·(σ + L)) | `GET /api/fuzzy` |
| S10 | Wildcard search | Trie + memo set | State-space DFS with memoization | O(V·P + M log M) | O(V·P) | `GET /api/pattern` |
| S11 | Longest prefix match | Trie | Single walk, remember last end | O(min(n, H)) | O(1) | `GET /api/longest-prefix` |
| S12 | Word segmentation | Trie + DP array | Dynamic programming | O(n·min(n, H)) | O(n) | `GET /api/segment` |
| S13 | Tab extension | Trie | Follow unbranched path | O(L + E) | O(E) | `GET /api/extend` |
| S14 | Traversals (DFS / BFS) | Call stack / FIFO queue | Recursive DFS, BFS level order | O(S) | O(H) DFS, O(width) BFS | `GET /api/traverse` |
| S15 | Structure statistics | Trie + queue | Full BFS, getsizeof | O(V) | O(width) | `GET /api/stats` |
| S16 | Benchmark vs alternatives | Hash set, sorted array, list | Equivalent queries, seeded timing | measured | measured | `GET /api/benchmark` |

## Algorithmic complexity

**Symbols** (as defined in [`SPEC.md`](docs/spec/SPEC.md)):

| Symbol | Meaning |
|---|---|
| L | length of the key or prefix |
| N | number of stored words |
| V | total number of nodes |
| S | number of nodes in the prefix's subtree |
| M | number of matching words (the result size) |
| k | result limit |
| H, h | height of the Trie, height of a subtree |
| σ | alphabet size |
| T | I3 cache threshold (500 words) |
| M_a | number of words in the I3 list of a cached ancestor a |
| S_v | nodes visited by the fuzzy search |
| P | pattern length |
| E | Tab-extension length |
| n | text length |

**Standard operations versus cache maintenance.** `search`, `starts_with` and `count_prefix` are
O(L) and independent of N. `insert` and `delete` also walk in O(L). With I3 enabled, they add
O(log M_a + M_a) for each cached ancestor: a binary search, then shifting list elements. This
maintenance is the price paid for fast queries.

**Two paths for `complete`:**
- **Cached path, O(L + M).** If the prefix node holds an I3 list, which is guaranteed when
  M ≥ T, the answer is one list copy. The cost is output-sensitive and optimal, since every result
  must be produced. It still grows with M, and therefore with N.
- **DFS path, O(L + S).** Otherwise M < T and the DFS visits the S subtree nodes. Pruning leaves no
  empty subtree, so S ≤ 1 + M·h < 1 + T·h. This bound depends on T and h, not on N. The worst
  measured cases on real dictionaries are therefore DFS prefixes just below T.

**Time–space trade-off (experiment K1).** On the full dictionary, the I3 lists cost +12.14 MiB:
- +6.35 MiB for the lists themselves;
- +5.79 MiB for the extra slot on every node.

Median insert goes from 4.5 to 66.8 µs, and delete from 6.1 to 38.9 µs. In return, prefixes with
large result sets no longer require a traversal.

## Performance and benchmarks

**How latency is measured.** The requirement concerns the data structure, so the figures below
are **algorithm time**: `time.perf_counter_ns` around the Trie call, with every result collected.
Two other costs are measured separately and reported on their own:

- **Terminal output.** Printing thousands of words to a terminal can take milliseconds, and that
  cost comes from the terminal, not from the Trie.
- **HTTP round trip.** It adds JSON encoding, the socket and one SQLite write to the query log.

Adding these costs to the algorithm figure would hide what the Trie itself costs.

### 1. Scalability benchmark: full dictionary (234,456 words, 2026-12-04)

Apple M5, Python 3.9.6, seed 2026. 1,200 random prefixes (lengths 1–6), median of 5 repeats per
prefix, GC paused during measurement. Full report:
[`benchmarks/results/benchmark.md`](benchmarks/results/benchmark.md).

| | Before K1 (DFS only) | After K1 (I3 lists) |
|---|---|---|
| All completions under 1 ms | 72.8 % | **100 %** |
| p99, all 1,200 prefixes | 16.59 ms | 299.2 µs |
| Median of 1-letter prefixes | 7.94 ms | 42.2 µs |
| Median / max, all prefixes (after K1) | — | 12.9 µs / 529.8 µs |
| Insert / delete median | 4.5 µs / 6.1 µs | 66.8 µs / 38.9 µs |
| Memory (tracemalloc) | 184.97 MiB | 197.11 MiB |

- **Before K1:** cost is linear in the result count, about 0.68 µs per result (R² = 0.995). A
  one-letter prefix returns around 13,700 words.
- **Limit of 10:** with only the first 10 alphabetical words requested, 100 % of prefixes finish
  under 1 ms (p99 ≈ 13 µs).
- **Ranked top-10 (S07):** a different query. It must visit the whole subtree: 69 % under 1 ms,
  unchanged by K1.
- **Ordered children (I1):** sorting children at each visit instead would cost +98.8 %.
- **Against the alternatives:**
  - A sorted array answers prefix ranges faster, using a C-level slice, and takes far less memory.
  - The Trie wins at dynamic insertion: 4.6 µs against 57 µs median at N = 234k.
  - The Trie also wins at prefix counting, fuzzy search and segmentation, where an array cannot
    prune the search.
- **Empty prefix:** a separate spot check on 2026-12-06, outside the 1,200-prefix sample. Returning
  all 234,456 words took 0.74 ms (median of 7 calls).

### 2. Default dictionary selection (50,000 words, 2026-12-06)

The default `english_50k.txt` is a seeded random sample of the full dictionary; no words or prefixes
were picked by hand. To choose its size, four sizes were measured on the same machine (algorithm
time, median of 5 calls per prefix, GC paused):
- **Sampled:** 1,200 random prefixes.
- **Difficult:** every 1- and 2-letter prefix, plus the 30 largest subtrees without an I3 list.

| Words | Nodes | Load (ms) | Memory (MiB) | Sampled median / p99 / max µs | Difficult p99 / max µs | Empty prefix µs | < 1 ms |
|---|---|---|---|---|---|---|---|
| 10,000 | 57,268 | 49 | 15.3 | 2.5 / 283.5 / 296.8 | 266.1 / 299.7 | 18.7 | 100 % |
| 25,000 | 127,023 | 152 | 33.7 | 3.8 / 235.0 / 287.1 | 247.2 / 269.1 | 49.5 | 100 % |
| **50,000** | 227,591 | 286 | 60.0 | 4.8 / 209.8 / 267.5 | 240.2 / 263.1 | 92.4 | 100 % |
| 234,456 | 758,897 | 1,361 | 197.1 | 6.6 / 151.8 / 245.6 | 208.6 / 243.7 | 771.4 | 100 % |

**Why 50,000 words:**
- It loads in under 0.3 s.
- It still shows I3 lists, DFS, pruning and prefix sharing.
- Its empty prefix leaves a wide margin.

Every size kept all sampled typed prefixes under 1 ms, so the target did not decide the choice.

**Other latencies at 50k:**
- **HTTP** (200 requests, all results, GC on): algorithm median 15.8 µs and p99 290 µs, against a
  round trip of 302 µs median and 769 µs p99.
- **Terminal:** printing all 50,000 words takes 6.9 ms.

### 3. Final verification on the default dictionary (release audit, 2026-12-06)

In-process `Trie.complete` timing on `english_50k.txt`, with every result returned:

| Check | Result |
|---|---|
| 1,000 random prefixes | **100 % under 1 ms**, p99 238.2 µs, max 378.2 µs |
| Hardest prefix without a list (`pro`, 494 words, DFS path), median | 272.0 µs |
| Empty prefix (50,000 words, list copy), median | 65.7 µs |

**Scope of the claim.** These are measurements on one machine, using natural-language
dictionaries. They are not a universal guarantee:
- Timings vary from run to run. Across runs, the worst case at 50k was measured at 263–284 µs.
- The DFS bound 1 + T·h is loose. A deliberately adversarial word list with very deep, unbranched
  subtrees could push an uncached prefix above 1 ms.
- Interactive single calls, like the 279.9 µs in the autocomplete screenshot, run with the garbage
  collector on and are noisier than benchmark medians.

## Technology stack

| Layer | Technology |
|---|---|
| Core, algorithms, engine, CLI | Python ≥ 3.9, standard library only (`bisect`, `heapq`, `argparse`, `readline`, `sqlite3`, `threading`, `http.server`, `tracemalloc`) |
| Persistence | SQLite in WAL mode |
| Tests | pytest ≥ 7 (dev dependency) |
| Interface (optional) | React 19, Vite 8, Tailwind CSS 4, native SVG for the tree; Node ≥ 18 to build |

## Project structure

```
worstree/
├── core/              TrieNode (__slots__, ordered children, I3 list) and Trie (S01–S04, S06–S08)
├── algorithms/        fuzzy (S09), pattern (S10), matching (S11, S13), segmentation (S12), traversal (S14)
├── analysis/          structure and memory statistics (S15)
├── io/loader.py       dictionary loading and validation report (S05)
├── benchmark/         baselines, experiments, measurement and report (S16)
├── engine.py          singleton façade, lock discipline, persistence protocol
├── storage/           SQLite schema and queries
├── concurrency/       readers–writer lock with writer preference
├── validation.py      normalisation (NFC + lower-case) and input contracts
├── api/               route table (endpoint → engine) and HTTP server
├── cli/main.py        REPL and one-shot commands
└── scenarios.py       S01–S16 catalogue
tests/                 unit, reference-model, concurrency, persistence, API and CLI tests
frontend/              React interface (separate build, presentation only)
data/dictionaries/     english_50k.txt (default), english_web2.txt, albanian_sample.txt
benchmarks/results/    saved benchmark report (JSON + Markdown)
docs/spec/SPEC.md      contracts, invariants and complexity notation
docs/figures/          screenshots and diagrams
```

## Installation and quick start

Requirements: Python ≥ 3.9 (no runtime dependencies). Node ≥ 18 is needed only to build the
interface.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest                    # 52 tests
.venv/bin/python -m worstree                  # interactive autocomplete (Tab completes from the Trie)
.venv/bin/python -m worstree complete photo   # one-shot: all 66 completions of "photo"
```

The editable install also provides a `worstree` command (`.venv/bin/worstree complete photo`).

Interface (built once, then served by the Python server):

```bash
cd frontend && npm install && npm run build && cd ..
.venv/bin/python -m worstree serve            # http://127.0.0.1:8000
```

For interface development, run `npm run dev` in `frontend/` while `serve` is running; Vite proxies
`/api`.

**Configuration.** These environment variables override the defaults:
- `WORSTREE_DB` sets the SQLite file;
- `WORSTREE_DICTIONARY` sets the default dictionary;
- `WORSTREE_DICTIONARIES` sets the dictionaries folder.

Point `WORSTREE_DB` at a temporary file to try mutations without touching your usual database.

## CLI usage

```
worstree [--dictionary FILE] {repl,complete,stats,bench,serve}
```

| Command | Purpose |
|---|---|
| `repl` (default) | Interactive autocomplete. Typing a prefix lists all its completions |
| `complete PREFIX [--limit N]` | Prints the completions once and exits |
| `stats` | Structure statistics (S15) |
| `bench [--quick] [--cache-only]` | Runs the benchmark suite (S16) and writes it to `benchmarks/results/`. `--cache-only` runs only the K1 experiment and adds it to the saved report |
| `serve [--host H] [--port P]` | Starts the HTTP API and the built interface |

To reproduce the full scalability report:
`.venv/bin/python -m worstree --dictionary english_web2.txt bench`.

**REPL commands:**

```
:top PREFIX [K]   ranked by learned frequency (S07)     :select WORD   count a choice
:search WORD (S02)   :insert WORD (S01)   :delete WORD (S04)   :count PREFIX (S03/S08)
:fuzzy WORD [D] (S09)   :pattern P (S10)   :longest TEXT (S11)   :segment TEXT (S12)
:extend PREFIX (S13)    :dfs/:bfs PREFIX (S14)   :stats (S15)   :load NAME (S05)
:limit N|all      cap printed completions     :history   :help   :quit
```

Example of a one-shot call:

```
$ .venv/bin/python -m worstree complete zyg
zygadenus      zygaenid       zygodactyl     zygomaxillary  zygomorphism   zygomorphous
zygophoric     zygophyceae    zygoptera      zygopteraceae  zygotaxis      zygotene
zygotic        zygozoospore
-- 14 completions | algorithm 29.5 µs | terminal output 0.04 ms
```

The summary line reports algorithm time and terminal output time separately. The Albanian sample
dictionary shows Unicode handling: `--dictionary albanian_sample.txt complete shk` returns
*shkencë, shkencëtar, shkollë, shkrim, shkrimtar*.

## API overview

All endpoints return JSON. The query parameters are validated, and limits are enforced by the
server.

| Method | Endpoint | Purpose | Scenario |
|---|---|---|---|
| GET | `/api/info`, `/api/health` | dictionary, word and node counts; liveness | — |
| GET | `/api/complete?prefix=&limit=` | all completions (optional limit) | S06 |
| GET | `/api/top?prefix=&k=` | top-k by frequency (k ≤ 100) | S07 |
| POST | `/api/words/{word}/select` | record a selection (frequency +1) | S07 |
| GET | `/api/search?word=` | exact search with trace | S02 |
| GET | `/api/starts-with?prefix=` | prefix check and count, with trace | S03, S08 |
| POST | `/api/words` | insert with trace (201 if new) | S01 |
| DELETE | `/api/words/{word}` | delete with pruning trace | S04 |
| POST | `/api/dictionary` | load a dictionary into a new Trie | S05 |
| GET | `/api/fuzzy?word=&distance=` | Levenshtein suggestions (distance 0–3) | S09 |
| GET | `/api/pattern?pattern=&limit=` | `?` / `*` wildcard search (limit ≤ 5,000, default 200) | S10 |
| GET | `/api/longest-prefix?text=` | longest stored prefix | S11 |
| GET | `/api/segment?text=` | word segmentation | S12 |
| GET | `/api/extend?prefix=` | Tab extension | S13 |
| GET | `/api/traverse?prefix=&order=&max_nodes=&depth=` | DFS / BFS order (max_nodes ≤ 300) | S14 |
| GET | `/api/tree?prefix=&depth=&max_nodes=` | bounded subtree view for drawing | S14 |
| GET | `/api/stats` | structure and memory statistics | S15 |
| GET | `/api/benchmark` | saved benchmark report | S16 |
| GET | `/api/history?limit=` | recent queries from the SQLite log | — |
| GET | `/api/scenarios` | the S01–S16 catalogue | — |

## Testing and verification

**Automated tests:** `.venv/bin/python -m pytest`, **52 tests**, last run on 2026-12-06 with all
passing. They cover:
- Trie operations and invariants (I1–I3, including hysteresis);
- 4,000 seeded random insert/delete operations checked against a reference set;
- the algorithms;
- the engine's persistence and replay;
- concurrent readers and writers;
- the API routes;
- the CLI.

**Release audit** (2026-12-06, separate from the test suite, run against a temporary database):

| Check | Result |
|---|---|
| Scenarios S01–S16 run through the engine | 16 / 16 verified |
| HTTP API end-to-end checks | 63 checks |
| Persistence (mutations survive restart and replay) and concurrent access | passed |
| Frontend production build, all 6 views loaded against the live API | passed |
| 1,000-prefix latency verification on the default dictionary | 100 % under 1 ms (see above) |

**Checks run for this README** (also against a temporary database):
- every screenshot in [`docs/figures/`](docs/figures/) was captured from real interactions with a
  local server;
- the CLI figure is a real REPL session;
- the CLI commands and examples shown in this README were run again; the full test suite, the
  benchmarks and the frontend build were not rerun, and their results above come from the runs cited.

## Limitations and future work

**Limitations:**
- **One process, one Trie.** The CLI and the API server each hold their own singleton. They see
  each other's changes only after a restart or a dictionary reload (both replay SQLite).
- **No universal latency bound.** The DFS path is bounded by 1 + T·h nodes, which is loose. The
  sub-millisecond results are measurements on natural-language dictionaries, not a proof (see
  [Scope of the claim](#3-final-verification-on-the-default-dictionary-release-audit-2026-12-06)).
- **Memory.** A pointer-based Trie in CPython uses roughly 13× the memory of a hash set holding the
  same words.
- **Write cost.** I3 makes insert and delete about 6–15× slower than without lists. That is fine
  for a read-heavy autocomplete workload, but not for heavy write workloads.
- **Word length.** Delete is recursive, so stored words are limited by validation to 64 characters.

**Future work:**
- A compressed (radix / Patricia) Trie or a DAWG to reduce the node count.
- An adaptive or per-subtree cache threshold.
- A shared engine process for the CLI and the API.
- A compiled core for lower constants.

## Academic context and references

The project was built for a Master's course in Data Structures & Algorithms. It follows a
spec-driven process: contracts, invariants and complexity bounds are written in
[`SPEC.md`](docs/spec/SPEC.md) before implementation and checked by tests.

1. E. Fredkin, “Trie memory,” *Communications of the ACM*, 3(9), 490–499, 1960.
2. D. E. Knuth, *The Art of Computer Programming, Vol. 3: Sorting and Searching*, 2nd ed., §6.3 “Digital Searching,” Addison-Wesley, 1998.
3. R. Sedgewick and K. Wayne, *Algorithms*, 4th ed., §5.2 “Tries,” Addison-Wesley, 2011.
4. T. H. Cormen, C. E. Leiserson, R. L. Rivest and C. Stein, *Introduction to Algorithms*, 4th ed., MIT Press, 2022.
5. V. I. Levenshtein, “Binary codes capable of correcting deletions, insertions, and reversals,” *Soviet Physics Doklady*, 10(8), 707–710, 1966.

## Data

- `data/dictionaries/english_web2.txt` is Webster's Second International (1934, public domain).
- `english_50k.txt`, the default, is a seeded 50,000-word sample of it. The command to regenerate it
  is in the dictionaries README.
- `albanian_sample.txt` is a small hand-curated list used to demonstrate Unicode (ë, ç).

Details are in [`data/dictionaries/README.md`](data/dictionaries/README.md).

## AI assistance disclosure

This project was developed with substantial help from an AI coding assistant: Claude Code (Anthropic),
running the Claude Opus 5.5 model.

- **What the assistant did:** drafted most of the source code, tests, benchmark tooling, frontend and
  technical documentation (`SPEC.md`, this README). It also ran the tests and benchmarks and proposed
  design options and corrections.
- **What the team did:** set the requirements and scope (the 16 scenarios, the academic concepts, the
  performance target). The team directed each phase and reviewed the results, chose between design
  options, approved every correction, and is responsible for the submitted work.
- **Measurements:** every benchmark number in this repository comes from real runs of this code
  (`worstree bench`). None were estimated or written by hand.
- **Git history:** commits are authored by the team member who made them. AI assistance is disclosed
  here instead of in per-commit trailers, and applies to the whole history.
