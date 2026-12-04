# Worstree benchmark results

2026-12-04T22:25:11+00:00 · Python 3.9.6 (CPython) · Apple M5 · macOS-26.5.2-arm64-arm-64bit  
Dictionary `english_web2.txt` (234,456 words) · seed 2026 · full run · time.perf_counter_ns, GC paused during measurement, median of repeats per query  
Trie in sections A–D: I3 word-list cache disabled (measured before K1)

## Autocomplete latency (1200 prefixes, 5 repeats each)

| Prefix length | Mean M | Max M | Walk median µs | All results median / p95 / p99 µs | All < 1 ms | Limit 10 p99 µs | Limit 10 < 1 ms | Top-10 p99 µs | Top-10 < 1 ms | CLI output median µs |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 13,702.1 | 24,937 | 0.5 | 7939.12 / 17445.46 / 18107.92 | 2.0% | 10.38 | 100.0% | 25091.92 | 1.5% | 2898.29 |
| 2 | 3,164.0 | 14,509 | 0.58 | 1268.79 / 10113.5 / 10656.88 | 45.5% | 13.58 | 100.0% | 15188.42 | 28.5% | 515.42 |
| 3 | 466.5 | 3,032 | 0.67 | 156.12 / 1370.5 / 2277.17 | 91.0% | 14.04 | 100.0% | 3201.33 | 88.0% | 53.04 |
| 4 | 121.5 | 2,043 | 0.75 | 25.33 / 382.88 / 1002.21 | 98.5% | 13.83 | 100.0% | 1377.67 | 96.5% | 8.42 |
| 5 | 46.5 | 998 | 0.83 | 8.96 / 140.04 / 517.46 | 100.0% | 14.04 | 100.0% | 688.79 | 99.5% | 3.83 |
| 6 | 18.5 | 474 | 0.92 | 4.38 / 61.83 / 204.83 | 100.0% | 12.96 | 100.0% | 312.46 | 100.0% | 2.33 |

| Matches M | Queries | All results median / p99 µs | All < 1 ms |
|---|---|---|---|
| 0-10 | 279 | 3.46 / 10.12 | 100.0% |
| 11-100 | 314 | 21.83 / 77.33 | 100.0% |
| 101-1000 | 224 | 226.04 / 872.62 | 100.0% |
| 1001-10000 | 248 | 2144.71 / 6631.17 | 23.0% |
| 10001-∞ | 135 | 11765.75 / 18221.5 | 0.0% |

Linear fit (all results): t ≈ -10.58 µs + 0.6844 µs × M (R² = 0.995).  
Overall < 1 ms: all results 72.8%, limit 10 100.0%, top-10 69.0%.

## Ordering ablation (PERF-3)

Invariant I1 median 1292.58 µs vs sorting children per visit 2630.38 µs → overhead 98.8% (children were already ordered, so this is a lower bound of the sorting cost).

## Structures across dataset sizes (S16)

Memory: tracemalloc allocations of the structure itself (word strings are shared input, excluded).

| N | Structure | Build ms | Memory MiB | search median µs | starts_with median µs | complete median / p99 µs |
|---|---|---|---|---|---|---|
| 1,000 | trie | 6.3 | 1.85 | 1.25 | 0.71 | 4.42 / 21.71 |
| 1,000 | sorted_array | 0.3 | 0.01 | 0.58 | 0.67 | 0.88 / 0.96 |
| 1,000 | hash_set | 0.1 | 0.03 | 0.21 | 29.54 | 82.54 / 93.33 |
| 1,000 | linear_list | 0.0 | 0.01 | 5.12 | 47.21 | 67.21 / 77.17 |
| 10,000 | trie | 58.6 | 14.66 | 1.25 | 0.67 | 14.29 / 159.54 |
| 10,000 | sorted_array | 3.5 | 0.08 | 0.67 | 0.71 | 0.96 / 1.21 |
| 10,000 | hash_set | 0.9 | 0.50 | 0.21 | 58.67 | 861.25 / 911.58 |
| 10,000 | linear_list | 0.1 | 0.08 | 51.33 | 393.67 | 719.04 / 749.42 |
| 50,000 | trie | 456.5 | 57.25 | 1.21 | 0.67 | 54.5 / 663.58 |
| 50,000 | sorted_array | 16.2 | 0.38 | 0.75 | 0.83 | 1.21 / 2.12 |
| 50,000 | hash_set | 4.8 | 2.00 | 0.25 | 63.88 | 4424.79 / 5655.12 |
| 50,000 | linear_list | 0.7 | 0.38 | 302.92 | 2338.42 | 3689.71 / 9484.88 |
| 100,000 | trie | 691.7 | 98.84 | 1.25 | 0.71 | 80.62 / 1489.96 |
| 100,000 | sorted_array | 35.1 | 0.76 | 0.75 | 0.83 | 1.29 / 3.21 |
| 100,000 | hash_set | 10.2 | 4.00 | 0.25 | 53.92 | 20925.62 / 29043.62 |
| 100,000 | linear_list | 1.6 | 0.76 | 542.12 | 4540.54 | 14030.08 / 26053.0 |
| 234,456 | trie | 1817.3 | 184.97 | 1.25 | 0.71 | 135.5 / 2245.0 |
| 234,456 | sorted_array | 67.2 | 1.79 | 0.75 | 0.83 | 1.5 / 8.96 |
| 234,456 | hash_set | 19.2 | 8.00 | 0.25 | 82.33 | 66131.42 / 74524.46 |
| 234,456 | linear_list | 4.1 | 1.79 | 3986.29 | 11438.25 | 23575.33 / 26744.75 |

## Insertion into a full index (996 new words, N = 234,456)

| Structure | median µs | p99 µs |
|---|---|---|
| trie | 4.62 | 8.38 |
| sorted_array | 56.92 | 108.54 |
| hash_set | 0.46 | 0.71 |

## HTTP API vs algorithm (200 requests per mode)

| Mode | Algorithm median / p99 µs | Round trip median / p99 µs |
|---|---|---|
| limit10 | 14.04 / 25.71 | 504.54 / 624.79 |
| all | 164.12 / 10678.88 | 707.29 / 13797.58 |

## K1 trade-off: cached sorted word lists (I3, T = 500, dropped below 250)

Measured 2026-12-04T23:01:16+00:00 in one run, same machine and seed; same 1200 prefixes as above, 5 repeats each. Before = cache disabled, after = cache enabled.  
Limit 10 = the first 10 words in lexicographic order; ranked Top-k (S07) is a different query and unchanged by K1.

| Prefix length | All: before median / p99 µs | All: after median / p99 µs | All < 1 ms before → after | Limit 10 p99 before → after µs | Limit 10 < 1 ms before → after |
|---|---|---|---|---|---|
| 1 | 8018.0 / 16937.0 | 42.17 / 89.0 | 2.0% → 100.0% | 9.88 → 0.79 | 100.0% → 100.0% |
| 2 | 1321.83 / 10426.75 | 7.12 / 239.04 | 44.5% → 100.0% | 13.67 → 8.46 | 100.0% → 100.0% |
| 3 | 150.92 / 2191.04 | 37.17 / 352.33 | 91.0% → 100.0% | 13.79 → 11.62 | 100.0% → 100.0% |
| 4 | 24.08 / 974.67 | 21.58 / 299.21 | 99.0% → 100.0% | 13.67 → 12.75 | 100.0% → 100.0% |
| 5 | 8.5 / 498.08 | 8.17 / 495.12 | 100.0% → 100.0% | 13.42 → 13.21 | 100.0% → 100.0% |
| 6 | 4.33 / 195.92 | 4.21 / 195.42 | 100.0% → 100.0% | 12.67 → 12.62 | 100.0% → 100.0% |
| all | 67.92 / 16588.38 | 12.88 / 299.21 | 72.8% → 100.0% | 13.5 → 12.58 | 100.0% → 100.0% |

| Matches M | Queries | All: before median / p99 µs | All: after median / p99 µs | All < 1 ms before → after |
|---|---|---|---|---|
| 0-10 | 279 | 3.5 / 10.0 | 3.38 / 9.67 | 100.0% → 100.0% |
| 11-100 | 314 | 21.17 / 76.58 | 20.96 / 76.25 | 100.0% → 100.0% |
| 101-1000 | 224 | 220.54 / 885.54 | 100.79 / 495.12 | 100.0% → 100.0% |
| 1001-10000 | 248 | 2144.83 / 6147.29 | 10.33 / 32.17 | 22.6% → 100.0% |
| 10001-∞ | 135 | 11459.46 / 16951.46 | 55.54 / 89.0 | 0.0% → 100.0% |

Cost of keeping the lists exact (999 new words inserted, then deleted):

| Operation | before median / p99 µs | after median / p99 µs |
|---|---|---|
| insert | 4.54 / 7.12 | 66.79 / 122.58 |
| delete | 6.12 / 10.0 | 38.92 / 67.96 |

Memory (tracemalloc, structure only): 190.76 MiB → 197.11 MiB (+6.35 MiB) · 250 cached nodes holding 770,336 word references · build 1170.9 → 2240.8 ms.
Both variants above already have the `cache` slot (8 bytes per node). Against the pre-K1 node layout (section B: 184.97 MiB) the total K1 overhead is +12.14 MiB (slot +5.79 MiB, lists +6.35 MiB).
