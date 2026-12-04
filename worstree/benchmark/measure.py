"""Timing primitives and summary statistics shared by all experiments."""
from __future__ import annotations

import gc
import time
from typing import Any, Callable, Dict, Sequence


def median_us(fn: Callable[[], Any], repeats: int) -> float:
    """Median wall time of `repeats` calls, in microseconds (perf_counter_ns)."""
    samples = []
    for _ in range(repeats):
        started = time.perf_counter_ns()
        fn()
        samples.append(time.perf_counter_ns() - started)
    samples.sort()
    return samples[len(samples) // 2] / 1000


def summarize(samples_us: Sequence[float]) -> Dict[str, float]:
    """Median / p95 / p99 (nearest rank) and the share of samples under 1 ms."""
    if not samples_us:
        return {}
    ordered = sorted(samples_us)

    def rank(p: float) -> float:
        return ordered[min(len(ordered) - 1, max(0, round(p * len(ordered)) - 1))]

    return {
        "n": len(ordered),
        "median_us": round(rank(0.5), 2),
        "p95_us": round(rank(0.95), 2),
        "p99_us": round(rank(0.99), 2),
        "max_us": round(ordered[-1], 2),
        "under_1ms_pct": round(100 * sum(v < 1000 for v in ordered) / len(ordered), 1),
    }


def gc_paused(fn: Callable[[], Any]) -> Any:
    # Like timeit: collector pauses would otherwise land on random samples.
    enabled = gc.isenabled()
    gc.collect()
    gc.disable()
    try:
        return fn()
    finally:
        if enabled:
            gc.enable()


def linear_fit(xs: Sequence[float], ys: Sequence[float]) -> Dict[str, float]:
    """Least squares y = a + b·x: the per-result cost b exposes the O(S) output term."""
    n = len(xs)
    mean_x, mean_y = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mean_x) ** 2 for x in xs)
    sxy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    b = sxy / sxx
    a = mean_y - b * mean_x
    ss_tot = sum((y - mean_y) ** 2 for y in ys)
    ss_res = sum((y - a - b * x) ** 2 for x, y in zip(xs, ys))
    return {"intercept_us": round(a, 2), "us_per_result": round(b, 4), "r_squared": round(1 - ss_res / ss_tot, 4)}
