import { useCallback, useEffect, useMemo, useState } from 'react'
import { fmt, query, useApi } from '../api'
import TrieTree, { EVENT_STYLES } from './TrieTree'
import { Button, Card, ErrorText, Select, TextInput } from './ui'

const STEP_MS = 320
const TREE_NODES = 90

// Paths of every node drawn by the exported tree.
function drawnPaths(view, into = new Set()) {
  into.add(view.path)
  view.children.forEach((child) => drawnPaths(child, into))
  return into
}

// Replays a sequence of real backend steps one at a time.
function usePlayback(length) {
  const [step, setStep] = useState(-1)
  useEffect(() => {
    if (step < 0 || step >= length - 1) return
    const timer = setTimeout(() => setStep(step + 1), STEP_MS)
    return () => clearTimeout(timer)
  }, [step, length])
  return [step, setStep]
}

export default function TrieExplorer({ onMutated }) {
  const { run, error, busy } = useApi()
  const [word, setWord] = useState('cart')
  const [outcome, setOutcome] = useState(null)
  const [trace, setTrace] = useState([])
  const [treePrefix, setTreePrefix] = useState('algo')
  const [depth, setDepth] = useState('4')
  const [tree, setTree] = useState(null) // { view, depth } as drawn
  const [order, setOrder] = useState([])
  const [visited, setVisited] = useState(0)
  const [traceStep, setTraceStep] = usePlayback(trace.length)
  const [orderStep, setOrderStep] = usePlayback(order.length)

  const loadTree = useCallback(async (prefix, levels) => {
    const res = await run(`/tree?${query({ prefix, depth: levels, max_nodes: TREE_NODES })}`)
    if (res) setTree(res.data.tree ? { view: res.data.tree, depth: Number(levels) } : null)
  }, [run])

  useEffect(() => { loadTree('algo', '4') }, [loadTree])

  async function operate(kind) {
    const requests = {
      insert: ['/words', { method: 'POST', body: { word } }],
      search: [`/search?${query({ word })}`],
      starts: [`/starts-with?${query({ prefix: word })}`],
      // The backend normalises (NFC, trim, lower-case); the UI sends the text as typed.
      delete: [`/words/${encodeURIComponent(word)}`, { method: 'DELETE' }],
    }
    const res = await run(...requests[kind])
    if (!res) return
    const data = res.data
    setOutcome({ kind, data })
    setOrder([])
    setOrderStep(-1)
    setTrace(data.trace)
    setTraceStep(0)
    const key = data.word ?? data.prefix
    const prefix = key.slice(0, Math.max(0, key.length - 4))
    setTreePrefix(prefix)
    await loadTree(prefix, String(Math.min(8, key.length - prefix.length + 1)))
    if (kind === 'insert' || kind === 'delete') onMutated?.()
  }

  // Traverses the subtree that is drawn (same prefix and depth) and animates the drawn nodes in Python's order.
  async function traverse(kind) {
    if (!tree) return
    const params = { prefix: tree.view.path, order: kind, depth: tree.depth, max_nodes: 300 }
    const res = await run(`/traverse?${query(params)}`)
    if (!res) return
    const drawn = drawnPaths(tree.view)
    setTrace([])
    setTraceStep(-1)
    setVisited(res.data.nodes.length)
    setOrder(res.data.nodes.filter((n) => drawn.has(n.path)))
    setOrderStep(0)
  }

  const highlight = useMemo(() => {
    const map = {}
    if (order.length) {
      order.slice(0, orderStep + 1).forEach((n) => { map[n.path] = 'visit' })
      if (order[orderStep]) map[order[orderStep].path] = 'current'
    } else {
      trace.slice(0, traceStep + 1).forEach(([event, path]) => { map[path] = event })
    }
    return map
  }, [order, orderStep, trace, traceStep])

  return (
    <div className="grid gap-5">
      <Card title="Basic operations with real execution traces" scenarios={['S01', 'S02', 'S03', 'S04', 'S08']}>
        <div className="flex flex-col gap-2 sm:flex-row">
          <TextInput value={word} onChange={(e) => setWord(e.target.value)} placeholder="word or prefix" />
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => operate('insert')} disabled={busy}>Insert</Button>
            <Button variant="secondary" onClick={() => operate('search')} disabled={busy}>Search</Button>
            <Button variant="secondary" onClick={() => operate('starts')} disabled={busy}>Starts with</Button>
            <Button variant="danger" onClick={() => operate('delete')} disabled={busy}>Delete</Button>
          </div>
        </div>
        <ErrorText error={error} />
        {outcome && <Outcome {...outcome} />}
        {trace.length > 0 && (
          <ol className="mt-3 flex flex-wrap items-center gap-1.5">
            {trace.map(([event, path], i) => (
              <li key={i} className={`rounded px-2 py-0.5 font-mono text-xs text-white transition ${i > traceStep ? 'opacity-25' : ''}`}
                  style={{ background: EVENT_STYLES[event].fill }} title={EVENT_STYLES[event].label}>
                {i + 1}. {event} “{path}”
              </li>
            ))}
            <li><button className="text-xs text-emerald-700 underline dark:text-emerald-400" onClick={() => setTraceStep(0)}>replay</button></li>
          </ol>
        )}
      </Card>

      <Card title="Trie structure and traversals" scenarios={['S14']}>
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <div className="w-40"><TextInput value={treePrefix} onChange={(e) => setTreePrefix(e.target.value)} placeholder="prefix" /></div>
          <Select value={depth} onChange={setDepth} options={[2, 3, 4, 5, 6].map((d) => [String(d), `${d} levels`])} />
          <Button variant="secondary" onClick={() => loadTree(treePrefix, depth)}>Show subtree</Button>
          <Button variant="secondary" onClick={() => traverse('dfs')}>Animate DFS (recursive)</Button>
          <Button variant="secondary" onClick={() => traverse('bfs')}>Animate BFS (queue)</Button>
        </div>
        <TrieTree tree={tree?.view} highlight={highlight} />
        <Legend />
        {order.length > 0 && (
          <>
            <p className="mt-3 font-mono text-xs leading-6 text-slate-600 dark:text-slate-300">
              {order.slice(0, orderStep + 1).map((n, i) => (
                <span key={i}>{i > 0 && ' → '}{n.path}{n.is_end && '•'}</span>
              ))}
            </p>
            {visited > order.length && (
              <p className="text-xs text-slate-500">
                Python visited {fmt.int(visited)} nodes down to depth {tree.depth}; the {order.length} drawn ones are animated in that order.
              </p>
            )}
          </>
        )}
      </Card>
    </div>
  )
}

function Outcome({ kind, data }) {
  const text = {
    insert: data.inserted ? `inserted “${data.word}”, ${data.nodes_created} new node(s)` : `“${data.word}” is already stored — no node created`,
    search: `“${data.word}” ${data.found ? 'is a stored word' : 'is not a stored word'}`,
    starts: `${data.found ? 'some' : 'no'} word starts with “${data.prefix}” — ${fmt.int(data.count)} word(s) (count read in O(L))`,
    delete: data.deleted ? `deleted “${data.word}”, ${data.nodes_pruned} node(s) pruned` : `“${data.word}” was not stored`,
  }[kind]
  return (
    <p className="mt-3 text-sm text-slate-700 dark:text-slate-300">
      {text} · <span className="font-mono">{fmt.us(data.elapsed_us)}</span> <span className="text-slate-500">(incl. trace recording)</span>
    </p>
  )
}

function Legend() {
  return (
    <div className="mt-2 flex flex-wrap gap-3 text-xs text-slate-500">
      <span><span className="mr-1 inline-block h-2.5 w-2.5 rounded-full border-2 border-emerald-600 bg-emerald-100 align-middle" />word end</span>
      {Object.entries(EVENT_STYLES).map(([key, { fill, label }]) => (
        <span key={key}><span className="mr-1 inline-block h-2.5 w-2.5 rounded-full align-middle" style={{ background: fill }} />{label}</span>
      ))}
      <span>+n = children not drawn</span>
    </div>
  )
}
