import { useCallback, useEffect, useState } from 'react'
import { fmt, useApi } from '../api'
import { Button, Card, ErrorText, Metric, Select } from './ui'

export default function StructurePanel({ info, onChanged }) {
  const { run, error, busy } = useApi()
  const [stats, setStats] = useState(null)
  const [history, setHistory] = useState([])
  const [report, setReport] = useState(null)
  const [choice, setChoice] = useState(info?.dictionary ?? '')

  const refresh = useCallback(async () => {
    const [s, h] = await Promise.all([run('/stats'), run('/history?limit=15')])
    if (s) setStats(s.data)
    if (h) setHistory(h.data)
  }, [run])

  const dictionary = info?.dictionary
  const words = info?.words
  useEffect(() => { refresh() }, [refresh, dictionary, words])
  useEffect(() => { if (info) setChoice(info.dictionary) }, [info])

  async function load() {
    const res = await run('/dictionary', { method: 'POST', body: { name: choice } })
    if (res) {
      setReport(res.data)
      onChanged?.()
    }
  }

  return (
    <div className="grid gap-5">
      <Card title="Dictionary loading and validation" scenarios={['S05']}>
        <div className="flex flex-wrap gap-2">
          <Select value={choice} onChange={setChoice} options={(info?.dictionaries ?? []).map((d) => [d, d])} />
          <Button onClick={load} disabled={busy}>Load into a new Trie</Button>
        </div>
        <ErrorText error={error} />
        {(report ?? info?.load_report) && <LoadReport report={report ?? info.load_report} />}
      </Card>

      {stats && (
        <Card title="Structure statistics and memory" scenarios={['S15']}>
          <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
            <Metric label="Words (N)" value={fmt.int(stats.words)} />
            <Metric label="Nodes (T)" value={fmt.int(stats.nodes)} hint={`${fmt.int(stats.total_characters)} characters stored`} />
            <Metric label="Prefix sharing" value={`${(stats.prefix_sharing * 100).toFixed(1)}%`} hint="characters saved by shared paths" />
            <Metric label="Height (H)" value={stats.height} />
            <Metric label="Leaf nodes" value={fmt.int(stats.leaf_nodes)} />
            <Metric label="Avg / max branching" value={`${stats.average_branching} / ${stats.max_branching}`} />
            <Metric label="Trie memory (getsizeof)" value={fmt.mib(stats.trie_bytes)} hint={`${stats.bytes_per_word} bytes per word, word strings included`} />
            <Metric label="Same words in a hash set" value={fmt.mib(stats.hash_set_bytes)} hint={`Trie uses ${(stats.trie_bytes / stats.hash_set_bytes).toFixed(1)}× more`} />
            <Metric label="Sorted word lists (I3)" value={fmt.mib(stats.cache_bytes)} hint={`${fmt.int(stats.cached_nodes)} nodes with ≥ 500 words; part of Trie memory`} />
          </div>
          <p className="mt-2 text-xs text-slate-500">
            sys.getsizeof sums shallow object sizes (nodes, children dicts, word strings, lists) and is an estimate.
            The benchmark (S16) uses tracemalloc, which counts the bytes actually allocated while building and excludes the
            shared word strings, so the two numbers measure different things and are not expected to match.
          </p>
          <LevelChart widths={stats.level_widths} />
        </Card>
      )}

      <Card title="Query log (SQLite)">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs text-slate-500"><tr><th className="py-1">Time (UTC)</th><th>Operation</th><th>Query</th><th className="text-right">Results</th><th className="text-right">Algorithm</th></tr></thead>
            <tbody className="font-mono dark:text-slate-300">
              {history.map((row, i) => (
                <tr key={i} className="border-t border-slate-100 dark:border-slate-800">
                  <td className="py-1 text-xs">{row.created_at}</td><td>{row.operation}</td><td>{row.query || '""'}</td>
                  <td className="text-right">{fmt.int(row.result_count)}</td><td className="text-right">{fmt.us(row.elapsed_us)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="mt-3"><Button variant="secondary" onClick={refresh}>Refresh</Button></div>
      </Card>
    </div>
  )
}

function LoadReport({ report }) {
  return (
    <div className="mt-4 grid grid-cols-2 gap-2 md:grid-cols-5">
      <Metric label="File" value={report.name} />
      <Metric label="Lines read" value={fmt.int(report.lines)} />
      <Metric label="Accepted" value={fmt.int(report.accepted)} />
      <Metric label="Duplicates / invalid" value={`${fmt.int(report.duplicates)} / ${fmt.int(report.invalid)}`} />
      <Metric label="Load time" value={`${report.elapsed_ms.toFixed(0)} ms`} />
    </div>
  )
}

function LevelChart({ widths }) {
  const max = Math.max(...widths)
  return (
    <div className="mt-5">
      <h3 className="mb-2 text-sm font-medium text-slate-700 dark:text-slate-300">Nodes per depth (BFS level widths)</h3>
      <div className="flex h-40 items-end gap-1">
        {widths.map((w, depth) => (
          <div key={depth} className="flex h-full flex-1 flex-col items-center" title={`depth ${depth}: ${fmt.int(w)} nodes`}>
            {/* The bar track takes the column's definite height, so a % height resolves. */}
            <div className="flex w-full flex-1 items-end">
              <div className="w-full rounded-t bg-emerald-500" style={{ height: `${Math.max(1, (w / max) * 100)}%` }} />
            </div>
            <span className="mt-1 text-[10px] text-slate-500">{depth}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
