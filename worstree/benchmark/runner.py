"""Entry point of the benchmark suite: runs experiments A–E with a fixed seed and saves the report."""
from __future__ import annotations

import json
import platform
import random
import subprocess
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from ..config import BENCHMARK_RESULTS_DIR as RESULTS_DIR, PROJECT_ROOT
from . import experiments
from .report import to_markdown

SEED = 2026


def run_suite(engine: Any, quick: bool = False, write: bool = True) -> Dict[str, Any]:
    """Run all experiments with a fixed seed and write JSON + Markdown summaries."""
    words = engine.words()
    rng = random.Random(SEED)
    per_length, repeats = (40, 3) if quick else (200, 5)
    sizes = [s for s in (1_000, 10_000, 50_000, 100_000) if s < len(words)]
    sizes = sizes[:3] if quick else sizes + [len(words)]  # each size once, also for a small dictionary
    print(f"Benchmarking {len(words):,} words ({'quick' if quick else 'full'} run, seed {SEED})…")

    autocomplete = experiments.autocomplete_latency(words, rng, per_length, repeats)
    report = {
        "environment": _environment(engine.info()["dictionary"], len(words), quick),
        "autocomplete": autocomplete,
        "ordering_ablation": experiments.ordering_ablation(words, autocomplete["rows"], repeats),
        "scalability": experiments.scalability(words, rng, sizes, 30 if quick else 100, 3),
        "insertion": experiments.insertion_cost(words, rng, 200 if quick else 1_000),
        "http": experiments.http_latency(engine, rng, words, 50 if quick else 200),
        "cache_tradeoff": _cache_tradeoff(words, quick),
    }
    if write:
        _write(report, "benchmark-quick" if quick else "benchmark")
    print(to_markdown(report))
    return report


def run_cache_tradeoff(engine: Any, quick: bool = False) -> Dict[str, Any]:
    """Run only experiment E and add it to the saved report, keeping the earlier sections."""
    words = engine.words()
    stem = "benchmark-quick" if quick else "benchmark"
    path = RESULTS_DIR / f"{stem}.json"
    if not path.exists():
        raise SystemExit(f"{path.name} not found: run the full suite first (worstree bench{' --quick' if quick else ''})")
    report = json.loads(path.read_text(encoding="utf-8"))
    print(f"K1 trade-off on {len(words):,} words ({'quick' if quick else 'full'} run, seed {SEED})…")
    report["cache_tradeoff"] = {"environment": _environment(engine.info()["dictionary"], len(words), quick),
                                **_cache_tradeoff(words, quick)}
    _write(report, stem)
    print(to_markdown(report))
    return report


def _cache_tradeoff(words: Any, quick: bool) -> Dict[str, Any]:
    # A fresh generator with the same seed draws the same prefixes as experiment A.
    per_length, repeats = (40, 3) if quick else (200, 5)
    return experiments.cache_tradeoff(words, random.Random(SEED), per_length, repeats, 200 if quick else 1_000)


def _write(report: Dict[str, Any], stem: str) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / f"{stem}.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    (RESULTS_DIR / f"{stem}.md").write_text(to_markdown(report), encoding="utf-8")
    print(f"Results written to {RESULTS_DIR.relative_to(PROJECT_ROOT)}/{stem}.json|.md")


def _environment(dictionary: str, words: int, quick: bool) -> Dict[str, Any]:
    cpu: Optional[str] = platform.processor() or platform.machine()
    try:  # macOS exposes the marketing CPU name through sysctl
        cpu = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True,
                             text=True, timeout=2).stdout.strip() or cpu
    except (OSError, subprocess.SubprocessError):
        pass
    return {
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "cpu": cpu,
        "dictionary": dictionary,
        "words": words,
        "seed": SEED,
        "trie_cache_threshold": experiments.DEFAULT_CACHE_THRESHOLD,
        "mode": "quick" if quick else "full",
        "timer": "time.perf_counter_ns, GC paused during measurement, median of repeats per query",
    }
