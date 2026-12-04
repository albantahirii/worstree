import { useEffect, useState } from 'react'
import { fmt, useApi } from '../api'
import { Card, ErrorText, Metric } from './ui'

const STRUCTURES = ['trie', 'sorted_array', 'hash_set', 'linear_list']
const COLORS = { trie: '#10b981', sorted_array: '#0ea5e9', hash_set: '#f59e0b', linear_list: '#94a3b8' }

// Renders the last report written by `python -m worstree bench`; the UI never fabricates numbers.
export default function BenchmarkPanel() {
  const { run, error } = useApi()
  const [report, setReport] = useState(null)
  useEffect(() => { run('/benchmark').then((res) => res && setReport(res.data)) }, [run])

  if (error) return <Card title="Benchmarks" scenarios={['S16']}><ErrorText error={error} /></Card>
  if (!report) return null
  const { environment: env, autocomplete: ac, ordering_ablation: ab, insertion, http, cache_tradeoff: k1 } = report
  const baseline = env.trie_cache_threshold == null

  return (
    <div className="grid gap-5">
      <p className="text-sm text-slate-600 dark:text-slate-400">
        Measured {env.date} on {env.cpu}, Python {env.python}, {fmt.int(env.words)} words, seed {env.seed}. {env.timer}.
        {baseline && ' The sections below the K1 card are the baseline, measured before K1 with the word-list cache disabled.'}
      </p>
      {k1 && <CacheTradeoff k1={k1} preK1Kb={baseline ? report.scalability.at(-1).structures.trie.memory_kb : null} />}
      <Card title="Autocomplete latency vs prefix length" scenarios={['S06', 'S07']}>
        <div className="mb-4 grid grid-cols-2 gap-2 md:grid-cols-4">
          <Metric label="All results < 1 ms" value={`${ac.overall.complete_all_us.under_1ms_pct}%`} hint={`${ac.queries} random prefixes`} />
          <Metric label="Limit 10 < 1 ms" value={`${ac.overall.complete_limit10_us.under_1ms_pct}%`} hint={`p99 ${fmt.us(ac.overall.complete_limit10_us.p99_us)}`} />
          <Metric label="Top-10 < 1 ms" value={`${ac.overall.top10_us.under_1ms_pct}%`} hint="must visit the whole subtree" />
          <Metric label="Cost per result" value={`${ac.linear_fit_complete_all.us_per_result} µs`} hint={`linear fit, R² = ${ac.linear_fit_complete_all.r_squared}`} />
        </div>
        <Table
          head={['Prefix length', 'Mean M', 'Walk median', 'All: median / p99', 'All < 1 ms', 'Limit 10 p99', 'Top-10 p99', 'CLI output median']}
          rows={ac.by_prefix_length.map((r) => [
            r.prefix_length, fmt.int(Math.round(r.mean_matches)), fmt.us(r.walk_us.median_us),
            `${fmt.us(r.complete_all_us.median_us)} / ${fmt.us(r.complete_all_us.p99_us)}`,
            `${r.complete_all_us.under_1ms_pct}%`, fmt.us(r.complete_limit10_us.p99_us), fmt.us(r.top10_us.p99_us),
            fmt.us(r.cli_output_us.median_us),
          ])}
        />
        <p className="mt-3 text-sm text-slate-600 dark:text-slate-400">
          Unbounded autocomplete is O(L + S): its time follows the number of results, not the dictionary size.
          Sorting children at query time instead of keeping them ordered (invariant I1) costs +{ab.sorting_overhead_pct}%.
        </p>
      </Card>

      <Card title="Trie vs alternative structures" scenarios={['S16']}>
        <ComplexityBars rows={report.scalability} metric="complete" label="complete(prefix) median, log scale" />
        <p className="mb-2 text-xs text-slate-500">Memory: tracemalloc allocations of the structure itself; the word strings are shared input and excluded.</p>
        <Table
          head={['N', 'Structure', 'Build', 'Memory (tracemalloc)', 'search', 'starts_with', 'complete median']}
          rows={report.scalability.flatMap((row) => STRUCTURES.map((name) => {
            const s = row.structures[name]
            return [fmt.int(row.words), name, `${s.build_ms} ms`, fmt.mib(s.memory_kb * 1024),
              fmt.us(s.search.median_us), fmt.us(s.starts_with.median_us), fmt.us(s.complete.median_us)]
          }))}
        />
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title={`Insertion into a full index (N = ${fmt.int(insertion.words)})`}>
          <Table head={['Structure', 'Median', 'p99']}
                 rows={['trie', 'sorted_array', 'hash_set'].map((n) => [n, fmt.us(insertion[n].median_us), fmt.us(insertion[n].p99_us)])} />
        </Card>
        <Card title="HTTP API vs algorithm time">
          <Table head={['Mode', 'Algorithm median / p99', 'Round trip median / p99']}
                 rows={['limit10', 'all'].map((m) => [m,
                   `${fmt.us(http[m].algorithm.median_us)} / ${fmt.us(http[m].algorithm.p99_us)}`,
                   `${fmt.us(http[m].round_trip.median_us)} / ${fmt.us(http[m].round_trip.p99_us)}`])} />
        </Card>
      </div>
    </div>
  )
}

function Table({ head, rows }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="text-xs text-slate-500"><tr>{head.map((h) => <th key={h} className="py-1 pr-3">{h}</th>)}</tr></thead>
        <tbody className="font-mono tabular-nums dark:text-slate-300">
          {rows.map((row, i) => (
            <tr key={i} className="border-t border-slate-100 dark:border-slate-800">
              {row.map((cell, j) => <td key={j} className="py-1 pr-3">{cell}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ComplexityBars({ rows, metric, label }) {
  const values = rows.flatMap((r) => STRUCTURES.map((s) => r.structures[s][metric].median_us))
  const max = Math.log10(Math.max(...values) * 1.2)
  const min = Math.log10(Math.min(...values) / 2)
  const width = (v) => `${(100 * (Math.log10(v) - min)) / (max - min)}%`
  return (
    <div className="mb-5">
      <h3 className="mb-2 text-sm font-medium text-slate-700 dark:text-slate-300">{label}</h3>
      <div className="grid gap-3">
        {rows.map((row) => (
          <div key={row.words}>
            <div className="mb-1 text-xs text-slate-500">N = {fmt.int(row.words)}</div>
            {STRUCTURES.map((s) => (
              <div key={s} className="flex items-center gap-2 text-xs">
                <span className="w-24 shrink-0 text-slate-500">{s}</span>
                {/* The bar is a share of its own track, so the value label never wraps or overflows. */}
                <div className="min-w-0 flex-1">
                  <div className="h-3 rounded" style={{ width: width(row.structures[s][metric].median_us), background: COLORS[s] }} />
                </div>
                <span className="w-20 shrink-0 whitespace-nowrap text-right font-mono text-slate-600 dark:text-slate-300">{fmt.us(row.structures[s][metric].median_us)}</span>
              </div>
            ))}
          </div>
        ))}
      </div>
    </div>
  )
}

// K1: same prefixes, same run, Trie without vs with the I3 sorted word lists.
function CacheTradeoff({ k1, preK1Kb }) {
  const { overall: o, updates: u, memory_mib: m } = k1
  const preK1 = preK1Kb == null ? null : preK1Kb / 1024
  const pair = (b, a) => `${fmt.us(b)} → ${fmt.us(a)}`
  return (
    <Card title={`K1 time–space trade-off: sorted word lists on nodes with ≥ ${k1.threshold} words (I3)`} scenarios={['S06', 'S16']}>
      <div className="mb-4 grid grid-cols-2 gap-2 md:grid-cols-4">
        <Metric label="All results < 1 ms" value={`${o.all_before.under_1ms_pct}% → ${o.all_after.under_1ms_pct}%`}
                hint={`${k1.queries} prefixes, max ${fmt.us(o.all_after.max_us)} after`} />
        <Metric label="All results p99" value={pair(o.all_before.p99_us, o.all_after.p99_us)} />
        <Metric label="Insert / delete median" value={`${fmt.us(u.insert_after.median_us)} / ${fmt.us(u.delete_after.median_us)}`}
                hint={`was ${fmt.us(u.insert_before.median_us)} / ${fmt.us(u.delete_before.median_us)}`} />
        <Metric label="Memory (tracemalloc)" value={`+${(m.after - m.before).toFixed(2)} MiB`}
                hint={`${m.before} → ${m.after} MiB · ${fmt.int(k1.cached_nodes)} cached nodes`} />
      </div>
      <Table
        head={['Prefix length', 'All: median before → after', 'All: p99 before → after', 'All < 1 ms', 'Limit 10 p99 before → after']}
        rows={k1.by_prefix_length.map((r) => [
          r.prefix_length, pair(r.all_before.median_us, r.all_after.median_us), pair(r.all_before.p99_us, r.all_after.p99_us),
          `${r.all_before.under_1ms_pct}% → ${r.all_after.under_1ms_pct}%`, pair(r.limit10_before.p99_us, r.limit10_after.p99_us),
        ])}
      />
      <p className="mt-3 text-sm text-slate-600 dark:text-slate-400">
        A cached node answers complete(prefix) with one list copy instead of a traversal; insert and delete pay a binary
        search plus an element shift in each cached ancestor list. Limit 10 returns the first 10 words alphabetically;
        ranked Top-k by frequency (S07) is a different query and is not changed by K1. Measured {k1.environment?.date}.
        {preK1 != null && ` Both variants carry the new cache slot (8 bytes per node): against the pre-K1 node layout
        (${preK1.toFixed(2)} MiB) the total K1 overhead is +${(m.after - preK1).toFixed(2)} MiB.`}
      </p>
    </Card>
  )
}
