# Worstree

A Trie (prefix tree) engine in Python — `insert`, `search`, `starts_with`, `delete` —
with an autocomplete CLI that returns **all** completions for a typed prefix, 16
Trie-based scenarios, real benchmarks against alternative structures, an HTTP API
and a React + Tailwind UI that visualises the real execution in Python.

Master's project · Data Structures & Algorithms. Contracts: [`docs/spec/SPEC.md`](docs/spec/SPEC.md).

## Quick start

Requirements: Python ≥ 3.9 (no runtime dependencies), Node ≥ 18 only for the UI.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest                    # 51 tests
.venv/bin/python -m worstree                  # interactive autocomplete (Tab completes from the Trie)
.venv/bin/python -m worstree complete algo    # one-shot: all completions of "algo"
.venv/bin/python -m worstree bench            # full benchmark → benchmarks/results/
.venv/bin/python -m worstree bench --cache-only   # only the K1 before/after experiment
```

UI (built once, then served by the Python server):

```bash
cd frontend && npm install && npm run build && cd ..
.venv/bin/python -m worstree serve            # http://127.0.0.1:8000
```

For UI development run `npm run dev` in `frontend/` while `serve` is running; Vite proxies `/api`.
Use `--dictionary albanian_sample.txt` (or the UI) to switch to the Albanian dataset.

## Architecture

```
CLI (argparse + REPL)      React + Tailwind UI
          │                        │ JSON over HTTP
          │              HTTP API (stdlib ThreadingHTTPServer)
          └──────────┬─────────────┘
          WorstreeEngine — Singleton façade
     ┌──────────┬────┴─────────┬───────────────┐
   Trie     algorithms    ReadWriteLock   SQLite (WAL)
  (core)  S09–S14, stats  (concurrency)   mutations, frequencies, query log
```

Dependency rule: `core` ← `algorithms` / `analysis` ← `engine` ← `cli` / `api`. The core knows
nothing about I/O, databases or HTTP; the frontend contains no Trie logic.

| Path | Responsibility |
|------|----------------|
| `worstree/core/` | `TrieNode` (`__slots__`, ordered children, I3 word list) and `Trie` (S01–S04, S06–S08) |
| `worstree/algorithms/` | fuzzy (S09), wildcard (S10), longest match + Tab extension (S11, S13), segmentation (S12), traversals (S14) |
| `worstree/analysis/statistics.py` | structure and memory statistics (S15) |
| `worstree/io/loader.py` | dictionary loading and validation report (S05) |
| `worstree/benchmark/` | baselines, experiments, measurement, report (S16, PERF-1..4) |
| `worstree/engine.py` | Singleton façade, lock discipline, persistence protocol |
| `worstree/storage/database.py` | SQLite schema and queries |
| `worstree/concurrency/rwlock.py` | readers–writer lock with writer preference |
| `worstree/validation.py` | normalisation (NFC + lower-case) and input contracts |
| `worstree/api/` | routes (endpoint → engine) and HTTP server mechanics |
| `worstree/cli/main.py` | REPL and one-shot commands |
| `worstree/scenarios.py` | S01–S16 catalogue (served to the UI) |
| `frontend/` | React UI (separate build) |
| `tests/` | unit, reference-model, concurrency, persistence, API and CLI tests |

## Measured results (Apple M5, Python 3.9.6, 234,456 words)

Full report: [`benchmarks/results/benchmark.md`](benchmarks/results/benchmark.md) (regenerate with `worstree bench`).

Algorithm time, median of 5 repeats per prefix, same 1,200 random prefixes (lengths 1–6) in every row.

- **All completions, before K1** (DFS only): cost is linear in the result count, ≈ 0.68 µs per result
  (R² = 0.995). 100 % under 1 ms when M ≤ 1,000 results, 72.8 % overall; a one-letter prefix returns
  about 13,700 words and took 8.0 ms (median).
- **All completions, after K1** (invariant I3: nodes with ≥ 500 words keep a sorted word list, so a
  large prefix is answered by one list copy): **100 % of the 1,200 prefixes under 1 ms**, median
  12.9 µs, p99 299 µs, max 530 µs. The slowest cases now sit just under the threshold (≈ 500 words by
  DFS), not at one-letter prefixes (42 µs median).
- **The price of K1:** insert 4.5 → 66.8 µs and delete 6.1 → 38.9 µs (median), because each cached
  ancestor list is updated with a binary search and an element shift; memory +12.14 MiB (6.6 %):
  +6.35 MiB for 250 lists holding 770k references, +5.79 MiB for the extra slot on every node.
- **Autocomplete with a limit of 10** (first 10 words alphabetically): 100 % under 1 ms, p99 ≈ 13 µs.
  Ranked Top-10 by frequency (S07) is a different query; it must visit the whole subtree (69 % < 1 ms)
  and K1 does not change it.
- **Ordered children (invariant I1)** avoid sorting at query time; sorting per visit costs +98.8 %.
- **Versus alternatives:** a sorted array with binary search answers prefix ranges faster (a C-level
  slice) and uses far less memory. The Trie wins at dynamic insertion (4.6 µs vs 57 µs median at
  N = 234k) and at prefix counting, fuzzy search and segmentation, which arrays cannot prune.
- **Memory:** 758,897 nodes. Two measures, which count different things and are not expected to
  match: tracemalloc (S16, allocations of the structure only, shared word strings excluded) gives
  184.97 MiB before K1 and 197.11 MiB after; `sys.getsizeof` (S15, shallow sizes of nodes, dicts, lists
  and the word strings) is shown on the Structure tab.

Sections A–D of the report are the pre-K1 baseline; the K1 section compares both variants in one run.
Limitation: the singleton is per process, so the CLI and the API server see each other's changes only
after a restart or a dictionary reload (both replay SQLite).

## Data

`data/dictionaries/english_web2.txt` is Webster's Second International (1934, public domain).
`albanian_sample.txt` is a small hand-curated list used to demonstrate Unicode (ë, ç). Details are in
[`data/dictionaries/README.md`](data/dictionaries/README.md).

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
