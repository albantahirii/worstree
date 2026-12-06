"""Benchmark experiments A–D (PERF-1..4, S16). Each returns plain JSON-ready data."""
from __future__ import annotations

import json
import os
import random
import time
import tracemalloc
import urllib.parse
import urllib.request
import gc
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from ..cli.main import format_columns
from ..core import Trie, TrieNode
from .baselines import HashSetIndex, LinearListIndex, SortedArrayIndex
from .measure import gc_paused, linear_fit, median_us, summarize

MATCH_BUCKETS = ((0, 10), (11, 100), (101, 1_000), (1_001, 10_000), (10_001, 10 ** 9))
DEFAULT_CACHE_THRESHOLD = Trie().cache_threshold


def build_trie(words: List[str], cache_threshold: Optional[int] = DEFAULT_CACHE_THRESHOLD) -> Trie:
    trie = Trie(cache_threshold)
    for w in words:
        trie.insert(w)
    return trie


def sample_prefixes(words: List[str], rng: random.Random, per_length: int) -> List[Tuple[int, str]]:
    """`per_length` random prefixes of real words for each length 1–6."""
    queries: List[Tuple[int, str]] = []
    for length in range(1, 7):
        pool = [w for w in words if len(w) >= length]
        queries += [(length, rng.choice(pool)[:length]) for _ in range(per_length)]
    return queries


# --- experiment A: autocomplete latency on the full dictionary (PERF-1, PERF-2) ---------

def autocomplete_latency(words: List[str], rng: random.Random, per_length: int, repeats: int) -> Dict[str, Any]:
    trie = build_trie(words)
    queries = sample_prefixes(words, rng, per_length)

    with open(os.devnull, "w", encoding="utf-8") as sink:
        def measure() -> List[Dict[str, Any]]:
            rows = []
            for length, prefix in queries:
                results = trie.complete(prefix)
                rows.append({
                    "prefix": prefix,
                    "length": length,
                    "matches": len(results),
                    "walk_us": median_us(lambda: trie.node_for(prefix), repeats),
                    "complete_all_us": median_us(lambda: trie.complete(prefix), repeats),
                    "complete_limit10_us": median_us(lambda: trie.complete(prefix, 10), repeats),
                    "top10_us": median_us(lambda: trie.top_k(prefix, 10), repeats),
                    "cli_output_us": median_us(lambda: print(format_columns(results), file=sink), repeats),
                })
            return rows

        rows = gc_paused(measure)

    metrics = ("walk_us", "complete_all_us", "complete_limit10_us", "top10_us", "cli_output_us")
    by_length = []
    for length in range(1, 7):
        group = [r for r in rows if r["length"] == length]
        by_length.append({
            "prefix_length": length,
            "mean_matches": round(sum(r["matches"] for r in group) / len(group), 1),
            "max_matches": max(r["matches"] for r in group),
            **{m: summarize([r[m] for r in group]) for m in metrics},
        })
    by_matches = []
    for low, high in MATCH_BUCKETS:
        group = [r for r in rows if low <= r["matches"] <= high]
        if group:
            by_matches.append({"matches": f"{low}-{high if high < 10 ** 9 else '∞'}",
                               **{m: summarize([r[m] for r in group]) for m in metrics}})
    return {
        "queries": len(rows),
        "repeats_per_query": repeats,
        "overall": {m: summarize([r[m] for r in rows]) for m in metrics},
        "by_prefix_length": by_length,
        "by_match_count": by_matches,
        "linear_fit_complete_all": linear_fit([r["matches"] for r in rows], [r["complete_all_us"] for r in rows]),
        "rows": rows,
    }


# --- ablation: cost of ordering at query time (PERF-3) ----------------------------------

def _complete_sorting_children(node: TrieNode) -> List[str]:
    """DFS identical to Trie.complete except that children are sorted per visit (no invariant I1)."""
    results: List[str] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if current.word is not None:
            results.append(current.word)
        children = current.children
        if children:
            stack.extend(children[c] for c in sorted(children, reverse=True))
    return results


def ordering_ablation(words: List[str], rows: List[Dict[str, Any]], repeats: int) -> Dict[str, Any]:
    trie = build_trie(words)
    prefixes = [r["prefix"] for r in rows if r["length"] <= 3]
    for p in prefixes:
        assert _complete_sorting_children(trie.node_for(p)) == trie.complete(p)

    def measure() -> Tuple[List[float], List[float]]:
        with_invariant = [median_us(lambda: trie.complete(p), repeats) for p in prefixes]
        sorting = [median_us(lambda: _complete_sorting_children(trie.node_for(p)), repeats) for p in prefixes]
        return with_invariant, sorting

    with_invariant, sorting = gc_paused(measure)
    total_a, total_b = sum(with_invariant), sum(sorting)
    return {
        "queries": len(prefixes),
        "invariant_I1": summarize(with_invariant),
        "sort_at_query": summarize(sorting),
        "sorting_overhead_pct": round(100 * (total_b - total_a) / total_a, 1),
        "note": "children were already ordered, so this is a lower bound of the sorting cost",
    }


# --- experiment B: structures and dataset sizes (S16-R1) --------------------------------

def scalability(words: List[str], rng: random.Random, sizes: Sequence[int], queries: int,
                repeats: int) -> List[Dict[str, Any]]:
    builders: Dict[str, Callable[[List[str]], Any]] = {
        "trie": build_trie,
        "sorted_array": SortedArrayIndex,
        "hash_set": HashSetIndex,
        "linear_list": LinearListIndex,
    }
    table = []
    for size in sizes:
        sample = words if size >= len(words) else sorted(rng.sample(words, size))
        probes = rng.sample(sample, min(queries, len(sample)))
        prefixes = [w[:3] for w in probes]
        reference = SortedArrayIndex(sample)
        row: Dict[str, Any] = {"words": len(sample), "structures": {}}
        for name, build in builders.items():
            started = time.perf_counter()
            index = build(sample)
            build_ms = (time.perf_counter() - started) * 1000
            for p in prefixes:  # S16-R1: equivalent answers before any timing
                assert index.complete(p) == reference.complete(p), (name, p)

            def measure() -> Dict[str, Any]:
                return {
                    "search": summarize([median_us(lambda: index.search(w), repeats) for w in probes]),
                    "starts_with": summarize([median_us(lambda: index.starts_with(p), repeats) for p in prefixes]),
                    "complete": summarize([median_us(lambda: index.complete(p), repeats) for p in prefixes]),
                }

            timings = gc_paused(measure)
            row["structures"][name] = {"build_ms": round(build_ms, 1),
                                       "memory_kb": _structural_memory_kb(build, sample), **timings}
        table.append(row)
    return table


def _structural_memory_kb(build: Callable[[List[str]], Any], sample: List[str]) -> float:
    """Bytes allocated by the structure itself; the word strings are shared input and excluded."""
    gc.collect()
    tracemalloc.start()
    index = build(sample)
    current, _ = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    del index
    return round(current / 1024, 1)


# --- experiment C: dynamic insertion ------------------------------------------------------

def insertion_cost(words: List[str], rng: random.Random, count: int) -> Dict[str, Any]:
    """Inserting new words into a full index: O(L) Trie vs O(N) sorted-array shifting."""
    new_words = list({rng.choice(words) + "zq" for _ in range(count)} - set(words))
    result = {"words": len(words), "inserted": len(new_words)}
    for name, build in (("trie", build_trie), ("sorted_array", SortedArrayIndex), ("hash_set", HashSetIndex)):
        index = build(words)

        def measure() -> List[float]:
            samples = []
            for w in new_words:
                started = time.perf_counter_ns()
                index.insert(w)
                samples.append((time.perf_counter_ns() - started) / 1000)
            return samples

        result[name] = summarize(gc_paused(measure))
    return result


# --- experiment D: HTTP round trip vs algorithm time (PERF-1) ---------------------------

def http_latency(engine: Any, rng: random.Random, words: List[str], requests: int) -> Dict[str, Any]:
    from ..api.server import start_background

    server = start_background(engine, "127.0.0.1", 0)
    port = server.server_address[1]
    prefixes = [rng.choice([w for w in words if len(w) >= 3])[: rng.randint(2, 4)] for _ in range(requests)]
    out: Dict[str, Any] = {"requests_per_mode": len(prefixes)}
    try:
        for mode, limit in (("limit10", "&limit=10"), ("all", "")):
            round_trip, algorithm = [], []
            for p in prefixes:
                url = f"http://127.0.0.1:{port}/api/complete?prefix={urllib.parse.quote(p)}{limit}"
                started = time.perf_counter_ns()
                with urllib.request.urlopen(url) as response:
                    payload = json.loads(response.read())
                round_trip.append((time.perf_counter_ns() - started) / 1000)
                algorithm.append(payload["elapsed_us"])
            out[mode] = {"round_trip": summarize(round_trip), "algorithm": summarize(algorithm)}
    finally:
        server.shutdown()
        server.server_close()
    return out


# --- experiment E: K1 time–space trade-off (invariant I3, cached sorted word lists) -----

def cache_tradeoff(words: List[str], rng: random.Random, per_length: int, repeats: int,
                   mutations: int, threshold: int = DEFAULT_CACHE_THRESHOLD) -> Dict[str, Any]:
    """Same prefixes, same run: Trie without the I3 cache (before) vs with it (after)."""
    variants = {"before": None, "after": threshold}
    tries, build_ms = {}, {}
    for name, value in variants.items():
        started = time.perf_counter()
        # GC paused: otherwise the second build also pays for scanning the first Trie.
        tries[name] = gc_paused(lambda: build_trie(words, value))
        build_ms[name] = round((time.perf_counter() - started) * 1000, 1)
    queries = sample_prefixes(words, rng, per_length)
    for _, prefix in queries:  # equivalent answers before any timing
        assert tries["before"].complete(prefix) == tries["after"].complete(prefix), prefix

    def measure() -> List[Dict[str, Any]]:
        rows = []
        for length, prefix in queries:
            row: Dict[str, Any] = {"length": length, "matches": tries["before"].count_prefix(prefix)}
            for name, trie in tries.items():
                row[f"all_{name}"] = median_us(lambda: trie.complete(prefix), repeats)
                row[f"limit10_{name}"] = median_us(lambda: trie.complete(prefix, 10), repeats)
            rows.append(row)
        return rows

    rows = gc_paused(measure)
    metrics = ("all_before", "all_after", "limit10_before", "limit10_after")
    by_length = [{"prefix_length": n, **{m: summarize([r[m] for r in rows if r["length"] == n]) for m in metrics}}
                 for n in range(1, 7)]
    by_matches = []
    for low, high in MATCH_BUCKETS:
        group = [r for r in rows if low <= r["matches"] <= high]
        if group:
            by_matches.append({"matches": f"{low}-{high if high < 10 ** 9 else '∞'}",
                               **{m: summarize([r[m] for r in group]) for m in metrics}})

    # Insert then delete the same new words: the cost of keeping cached lists exact.
    new_words = sorted({rng.choice(words) + "zq" for _ in range(mutations)} - set(words))
    rng.shuffle(new_words)
    updates: Dict[str, Any] = {"words": len(new_words)}
    for name, trie in tries.items():
        def timed(operation: Callable[[str], bool]) -> List[float]:
            samples = []
            for w in new_words:
                started = time.perf_counter_ns()
                operation(w)
                samples.append((time.perf_counter_ns() - started) / 1000)
            return samples

        updates[f"insert_{name}"] = summarize(gc_paused(lambda: timed(trie.insert)))
        updates[f"delete_{name}"] = summarize(gc_paused(lambda: timed(trie.delete)))

    # Counted after the insert/delete run: hysteresis may keep a list that a fresh load lacks.
    cached = [n for n in _all_nodes(tries["after"].root) if n.cache is not None]
    memory = {name: round(_structural_memory_kb(lambda ws: build_trie(ws, value), words) / 1024, 2)
              for name, value in variants.items()}
    return {
        "threshold": threshold,
        "drop_below": threshold // 2,
        "queries": len(rows),
        "repeats_per_query": repeats,
        "build_ms": build_ms,
        "overall": {m: summarize([r[m] for r in rows]) for m in metrics},
        "by_prefix_length": by_length,
        "by_match_count": by_matches,
        "updates": updates,
        "memory_mib": memory,
        "cached_nodes": len(cached),
        "cached_references": sum(len(n.cache) for n in cached),
        "note": "limit10 = first 10 words in lexicographic order; ranked Top-k (S07) is a different query",
    }


def _all_nodes(root: TrieNode) -> List[TrieNode]:
    nodes, stack = [], [root]
    while stack:
        node = stack.pop()
        nodes.append(node)
        stack.extend(node.children.values())
    return nodes
