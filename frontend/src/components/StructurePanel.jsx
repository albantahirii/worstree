import { useCallback, useEffect, useState } from 'react'
import { fmt, useApi } from '../api'
import { Button, Card, DataTable, ErrorText, Metric, Select } from './ui'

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
    <div className="grid min-w-0 gap-5">
      <Card title="Dictionary loading and validation" scenarios={['S05']} className="min-w-0">
        <div className="flex flex-wrap gap-2">
          <Select value={choice} onChange={setChoice} label="Dictionary file" options={(info?.dictionaries ?? []).map((d) => [d, d])} />
          <Button onClick={load} disabled={busy}>Load into a new Trie</Button>
        </div>
        <ErrorText error={error} />
        {(report ?? info?.load_report) && <LoadReport report={report ?? info.load_report} />}
      </Card>

      {stats && (
        <Card title="Structure statistics and memory" scenarios={['S15']} className="min-w-0">
          <div className="grid grid-cols-2 gap-2.5 md:grid-cols-3">
            <Metric label="Words (N)" value={fmt.int(stats.words)} emphasis="gold" />
            <Metric label="Nodes (V)" value={fmt.int(stats.nodes)} hint={`${fmt.int(stats.total_characters)} characters stored`} />
            <Metric label="Prefix sharing" value={`${(stats.prefix_sharing * 100).toFixed(1)}%`} hint="characters saved by shared paths" />
            <Metric label="Height (H)" value={stats.height} />
            <Metric label="Leaf nodes" value={fmt.int(stats.leaf_nodes)} />
            <Metric label="Avg / max branching" value={`${stats.average_branching} / ${stats.max_branching}`} />
            <Metric label="Trie memory (getsizeof)" value={fmt.mib(stats.trie_bytes)} hint={`${stats.bytes_per_word} bytes per word, word strings included`} />
            <Metric label="Same words in a hash set" value={fmt.mib(stats.hash_set_bytes)} hint={`Trie uses ${(stats.trie_bytes / stats.hash_set_bytes).toFixed(1)}× more`} />
            <Metric label="Sorted word lists (I3)" value={fmt.mib(stats.cache_bytes)} hint={`${fmt.int(stats.cached_nodes)} nodes with ≥ 500 words; part of Trie memory`} />
          </div>
          <p className="mt-3 max-w-4xl text-xs leading-5 text-faint">
            sys.getsizeof sums shallow object sizes (nodes, children dicts, word strings, lists) and is an estimate.
            The benchmark (S16) uses tracemalloc, which counts the bytes actually allocated while building and excludes the
            shared word strings, so the two numbers measure different things and are not expected to match.
          </p>
          <LevelChart widths={stats.level_widths} />
        </Card>
      )}

      <Card title="Query log (SQLite)" className="min-w-0" actions={<Button variant="secondary" onClick={refresh}>Refresh</Button>}>
        <DataTable dense
          head={['Time (UTC)', 'Operation', 'Query', 'Results', 'Algorithm']}
          align={[null, null, null, 'right', 'right']}
          rows={history.map((row) => [
            <span key="t" className="text-[11.5px] text-muted">{row.created_at}</span>,
            <span key="o" className="text-mint">{row.operation}</span>,
            row.query || '""',
            fmt.int(row.result_count),
            <span key="a" className="text-gold">{fmt.us(row.elapsed_us)}</span>,
          ])}
        />
      </Card>
    </div>
  )
}

function LoadReport({ report }) {
  return (
    <div className="mt-5 grid grid-cols-2 gap-2.5 md:grid-cols-5">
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
    <div className="glass-quiet mt-6 rounded-xl p-4">
      <h3 className="mb-3 text-[12px] font-medium text-muted">Nodes per depth (BFS level widths)</h3>
      <div className="flex h-44 items-end gap-[3px]">
        {widths.map((w, depth) => (
          <div key={depth} className="flex h-full flex-1 flex-col items-center" title={`depth ${depth}: ${fmt.int(w)} nodes`}>
            {/* The bar track takes the column's definite height, so a % height resolves. */}
            <div className="flex w-full flex-1 items-end">
              <div className="w-full rounded-t-[3px] bg-gradient-to-t from-mint/25 to-mint/80 shadow-[0_0_12px_-2px_rgb(166_216_202/0.35)] transition-[height] duration-500"
                   style={{ height: `${Math.max(1, (w / max) * 100)}%` }} />
            </div>
            <span className="mt-1.5 font-mono text-[10px] text-faint">{depth}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
