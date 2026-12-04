"""Markdown rendering of a benchmark report produced by `runner.run_suite`."""
from __future__ import annotations

from typing import Any, Dict, List


def to_markdown(report: Dict[str, Any]) -> str:
    env, ac = report["environment"], report["autocomplete"]
    lines = [
        "# Worstree benchmark results", "",
        f"{env['date']} · Python {env['python']} ({env['implementation']}) · {env['cpu']} · {env['platform']}  ",
        f"Dictionary `{env['dictionary']}` ({env['words']:,} words) · seed {env['seed']} · {env['mode']} run · {env['timer']}  ",
        f"Trie in sections A–D: {_cache_label(env.get('trie_cache_threshold'))}", "",
        f"## Autocomplete latency ({ac['queries']} prefixes, {ac['repeats_per_query']} repeats each)", "",
        "| Prefix length | Mean M | Max M | Walk median µs | All results median / p95 / p99 µs | All < 1 ms | Limit 10 p99 µs | Limit 10 < 1 ms | Top-10 p99 µs | Top-10 < 1 ms | CLI output median µs |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in ac["by_prefix_length"]:
        a, l10, t10 = r["complete_all_us"], r["complete_limit10_us"], r["top10_us"]
        lines.append(f"| {r['prefix_length']} | {r['mean_matches']:,} | {r['max_matches']:,} | {r['walk_us']['median_us']} | "
                     f"{a['median_us']} / {a['p95_us']} / {a['p99_us']} | {a['under_1ms_pct']}% | {l10['p99_us']} | "
                     f"{l10['under_1ms_pct']}% | {t10['p99_us']} | {t10['under_1ms_pct']}% | {r['cli_output_us']['median_us']} |")
    lines += ["", "| Matches M | Queries | All results median / p99 µs | All < 1 ms |", "|---|---|---|---|"]
    for r in ac["by_match_count"]:
        a = r["complete_all_us"]
        lines.append(f"| {r['matches']} | {a['n']} | {a['median_us']} / {a['p99_us']} | {a['under_1ms_pct']}% |")
    fit, overall = ac["linear_fit_complete_all"], ac["overall"]
    lines += ["", f"Linear fit (all results): t ≈ {fit['intercept_us']} µs + {fit['us_per_result']} µs × M (R² = {fit['r_squared']}).  ",
              f"Overall < 1 ms: all results {overall['complete_all_us']['under_1ms_pct']}%, "
              f"limit 10 {overall['complete_limit10_us']['under_1ms_pct']}%, top-10 {overall['top10_us']['under_1ms_pct']}%."]
    ab = report["ordering_ablation"]
    lines += ["", "## Ordering ablation (PERF-3)", "",
              f"Invariant I1 median {ab['invariant_I1']['median_us']} µs vs sorting children per visit "
              f"{ab['sort_at_query']['median_us']} µs → overhead {ab['sorting_overhead_pct']}% ({ab['note']})."]
    lines += ["", "## Structures across dataset sizes (S16)", "",
              "Memory: tracemalloc allocations of the structure itself (word strings are shared input, excluded).", "",
              "| N | Structure | Build ms | Memory MiB | search median µs | starts_with median µs | complete median / p99 µs |",
              "|---|---|---|---|---|---|---|"]
    for row in report["scalability"]:
        for name, s in row["structures"].items():
            lines.append(f"| {row['words']:,} | {name} | {s['build_ms']} | {s['memory_kb'] / 1024:,.2f} | {s['search']['median_us']} | "
                         f"{s['starts_with']['median_us']} | {s['complete']['median_us']} / {s['complete']['p99_us']} |")
    ins = report["insertion"]
    lines += ["", f"## Insertion into a full index ({ins['inserted']} new words, N = {ins['words']:,})", "",
              "| Structure | median µs | p99 µs |", "|---|---|---|"]
    for name in ("trie", "sorted_array", "hash_set"):
        lines.append(f"| {name} | {ins[name]['median_us']} | {ins[name]['p99_us']} |")
    http = report["http"]
    lines += ["", f"## HTTP API vs algorithm ({http['requests_per_mode']} requests per mode)", "",
              "| Mode | Algorithm median / p99 µs | Round trip median / p99 µs |", "|---|---|---|"]
    for mode in ("limit10", "all"):
        a, rt = http[mode]["algorithm"], http[mode]["round_trip"]
        lines.append(f"| {mode} | {a['median_us']} / {a['p99_us']} | {rt['median_us']} / {rt['p99_us']} |")
    if "cache_tradeoff" in report:
        lines += _cache_section(report["cache_tradeoff"], _pre_k1_trie_mib(report))
    return "\n".join(lines) + "\n"


def _cache_label(threshold: Any) -> str:
    if threshold is None:
        return "I3 word-list cache disabled (measured before K1)"
    return f"I3 word-list cache on nodes with ≥ {threshold} words"


def _pre_k1_trie_mib(report: Dict[str, Any]) -> Any:
    """Trie memory of section B when it was measured with the pre-K1 node layout (no `cache` slot)."""
    if report["environment"].get("trie_cache_threshold") is not None:
        return None
    full = report["scalability"][-1]
    return round(full["structures"]["trie"]["memory_kb"] / 1024, 2) if full["words"] == report["environment"]["words"] else None


def _cache_section(ct: Dict[str, Any], pre_k1_mib: Any = None) -> List[str]:
    env = ct.get("environment")
    lines = ["", f"## K1 trade-off: cached sorted word lists (I3, T = {ct['threshold']}, dropped below {ct['drop_below']})", ""]
    if env:
        lines.append(f"Measured {env['date']} in one run, same machine and seed; same {ct['queries']} prefixes as above, "
                     f"{ct['repeats_per_query']} repeats each. Before = cache disabled, after = cache enabled.  ")
    lines += [f"Limit 10 = the first 10 words in lexicographic order; ranked Top-k (S07) is a different query and unchanged by K1.", "",
              "| Prefix length | All: before median / p99 µs | All: after median / p99 µs | All < 1 ms before → after | "
              "Limit 10 p99 before → after µs | Limit 10 < 1 ms before → after |",
              "|---|---|---|---|---|---|"]
    for r in ct["by_prefix_length"] + [{"prefix_length": "all", **ct["overall"]}]:
        b, a, lb, la = r["all_before"], r["all_after"], r["limit10_before"], r["limit10_after"]
        lines.append(f"| {r['prefix_length']} | {b['median_us']} / {b['p99_us']} | {a['median_us']} / {a['p99_us']} | "
                     f"{b['under_1ms_pct']}% → {a['under_1ms_pct']}% | {lb['p99_us']} → {la['p99_us']} | "
                     f"{lb['under_1ms_pct']}% → {la['under_1ms_pct']}% |")
    lines += ["", "| Matches M | Queries | All: before median / p99 µs | All: after median / p99 µs | All < 1 ms before → after |",
              "|---|---|---|---|---|"]
    for r in ct["by_match_count"]:
        b, a = r["all_before"], r["all_after"]
        lines.append(f"| {r['matches']} | {b['n']} | {b['median_us']} / {b['p99_us']} | {a['median_us']} / {a['p99_us']} | "
                     f"{b['under_1ms_pct']}% → {a['under_1ms_pct']}% |")
    u, m = ct["updates"], ct["memory_mib"]
    lines += ["", f"Cost of keeping the lists exact ({u['words']} new words inserted, then deleted):", "",
              "| Operation | before median / p99 µs | after median / p99 µs |", "|---|---|---|"]
    for op in ("insert", "delete"):
        b, a = u[f"{op}_before"], u[f"{op}_after"]
        lines.append(f"| {op} | {b['median_us']} / {b['p99_us']} | {a['median_us']} / {a['p99_us']} |")
    lines += ["", f"Memory (tracemalloc, structure only): {m['before']} MiB → {m['after']} MiB "
                  f"(+{round(m['after'] - m['before'], 2)} MiB) · {ct['cached_nodes']} cached nodes holding "
                  f"{ct['cached_references']:,} word references · build {ct['build_ms']['before']} → {ct['build_ms']['after']} ms."]
    if pre_k1_mib is not None:
        lines.append(f"Both variants above already have the `cache` slot (8 bytes per node). Against the pre-K1 node layout "
                     f"(section B: {pre_k1_mib} MiB) the total K1 overhead is +{round(m['after'] - pre_k1_mib, 2)} MiB "
                     f"(slot +{round(m['before'] - pre_k1_mib, 2)} MiB, lists +{round(m['after'] - m['before'], 2)} MiB).")
    return lines
