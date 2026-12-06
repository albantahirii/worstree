import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { fmt, query, useApi } from '../api'
import TrieTree, { EVENT_STYLES } from './TrieTree'
import { Button, Card, ErrorText, Select, TextInput } from './ui'

const STEP_MS = 320
const TREE_NODES = 90 // node budget requested from GET /api/tree (filled breadth-first by Python)
const TREE_NODES_MAX = 300 // the API's upper bound, used only when 90 nodes cannot hold an operation's trace
const TRAVERSE_NODES = 300 // the API's upper bound for max_nodes on GET /api/traverse

const label = (path) => path || '(root)'

// Paths of every node drawn by the exported tree.
function drawnPaths(view, into = new Set()) {
  into.add(view.path)
  view.children.forEach((child) => drawnPaths(child, into))
  return into
}
function hiddenTotal(view) {
  return view.children.reduce((sum, child) => sum + hiddenTotal(child), view.hidden)
}

// Trace paths that still exist after the operation (a missing child or a pruned node has no node to draw).
function expectedPaths(trace) {
  const last = new Map()
  trace.forEach(([event, path]) => last.set(path, event))
  return new Set([...last].filter(([, event]) => event !== 'miss' && event !== 'prune').map(([path]) => path))
}

// Replays a sequence of real backend steps one at a time; changing the step cancels the pending timer.
function usePlayback(length, ms = STEP_MS) {
  const [step, setStep] = useState(-1)
  useEffect(() => {
    if (step < 0 || step >= length - 1) return
    const timer = setTimeout(() => setStep(step + 1), ms)
    return () => clearTimeout(timer)
  }, [step, length, ms])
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
  const [walk, setWalk] = useState(null) // { kind, nodes, elapsed_us } as returned by /traverse
  const [traceStep, setTraceStep] = usePlayback(trace.length)
  const seq = useRef(0) // the latest request wins; older responses are ignored

  const drawn = useMemo(() => (tree ? drawnPaths(tree.view) : new Set()), [tree])
  // Steps of the traversal that land on a drawn node, in Python's order.
  const animated = useMemo(() => (walk ? walk.nodes.map((n, i) => ({ ...n, i })).filter((n) => drawn.has(n.path)) : []), [walk, drawn])
  const [orderStep, setOrderStep] = usePlayback(animated.length, 260)

  const clearPlayback = useCallback(() => {
    setTrace([])
    setTraceStep(-1)
    setWalk(null)
    setOrderStep(-1)
  }, [setTraceStep, setOrderStep])

  const loadTree = useCallback(async (prefix, levels) => {
    const id = ++seq.current
    const res = await run(`/tree?${query({ prefix, depth: levels, max_nodes: TREE_NODES })}`)
    if (!res || id !== seq.current) return
    clearPlayback()
    setTree(res.data.tree ? { view: res.data.tree, depth: Number(levels), budget: TREE_NODES } : null)
  }, [run, clearPlayback])

  useEffect(() => { loadTree('algo', '4') }, [loadTree])

  async function operate(kind) {
    const requests = {
      insert: ['/words', { method: 'POST', body: { word } }],
      search: [`/search?${query({ word })}`],
      starts: [`/starts-with?${query({ prefix: word })}`],
      // The backend normalises (NFC, trim, lower-case); the UI sends the text as typed.
      delete: [`/words/${encodeURIComponent(word)}`, { method: 'DELETE' }],
    }
    const id = ++seq.current
    clearPlayback()
    const res = await run(...requests[kind])
    if (!res || id !== seq.current) return
    const data = res.data
    setOutcome({ kind, data })
    if (kind === 'insert' || kind === 'delete') onMutated?.()

    // Choose the view: rooted up to four levels above the key, moving the root down only when the
    // breadth-first node budget would otherwise leave nodes of this trace out of the drawing; if no
    // 90-node view holds the whole trace, the same search is repeated with the API's 300-node maximum.
    const key = data.word ?? data.prefix
    const expected = expectedPaths(data.trace)
    let best = null
    search: for (const budget of [TREE_NODES, TREE_NODES_MAX]) {
      for (let k = Math.max(0, key.length - 4); k <= key.length; k++) {
        const prefix = key.slice(0, k)
        const levels = Math.min(8, key.length - k + 1)
        const r = await run(`/tree?${query({ prefix, depth: levels, max_nodes: budget })}`)
        if (id !== seq.current) return
        if (!r || !r.data.tree) break
        const paths = drawnPaths(r.data.tree)
        const covered = [...expected].filter((p) => paths.has(p)).length
        if (!best || covered > best.covered) best = { prefix, levels, budget, view: r.data.tree, covered }
        if (covered === expected.size) break search
      }
    }
    if (best) {
      setTreePrefix(best.prefix)
      setTree({ view: best.view, depth: best.levels, budget: best.budget })
    }
    setTrace(data.trace)
    setTraceStep(0)
  }

  // Traverses the subtree that is drawn (same prefix and depth) and animates the drawn nodes in Python's order.
  async function traverse(kind) {
    if (!tree) return
    const id = ++seq.current
    clearPlayback()
    const params = { prefix: tree.view.path, order: kind, depth: tree.depth, max_nodes: TRAVERSE_NODES }
    const res = await run(`/traverse?${query(params)}`)
    if (!res || id !== seq.current) return
    setWalk({ kind, nodes: res.data.nodes, elapsed_us: res.data.elapsed_us })
    setOrderStep(0)
  }

  const highlight = useMemo(() => {
    const map = {}
    if (walk) {
      animated.slice(0, orderStep + 1).forEach((n) => { map[n.path] = 'visit' })
      if (animated[orderStep]) map[animated[orderStep].path] = 'current'
    } else {
      trace.slice(0, traceStep + 1).forEach(([event, path]) => { map[path] = event })
    }
    return map
  }, [walk, animated, orderStep, trace, traceStep])

  const current = walk ? animated[orderStep]?.path ?? null : trace[traceStep]?.[1] ?? null
  const unreached = useMemo(() => {
    if (!walk) return null
    const returned = new Set(walk.nodes.map((n) => n.path))
    return new Set([...drawn].filter((p) => !returned.has(p)))
  }, [walk, drawn])

  return (
    <div className="grid min-w-0 gap-5">
      <Card title="Basic operations with real execution traces" scenarios={['S01', 'S02', 'S03', 'S04', 'S08']} className="min-w-0">
        <div className="flex min-w-0 flex-col gap-2 md:flex-row">
          <div className="min-w-0 flex-1">
            <TextInput value={word} onChange={(e) => setWord(e.target.value)} placeholder="word or prefix" aria-label="word or prefix"
                       onKeyDown={(e) => { if (e.key === 'Enter' && !busy) operate('search') }} />
          </div>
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
          <TracePanel trace={trace} step={traceStep} drawn={drawn} budget={tree?.budget} onReplay={() => setTraceStep(0)} />
        )}
      </Card>

      <Card title="Trie structure and traversals" scenarios={['S14']} className="min-w-0">
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <div className="w-full sm:w-44">
            <TextInput value={treePrefix} onChange={(e) => setTreePrefix(e.target.value)} placeholder="prefix" aria-label="subtree prefix"
                       onKeyDown={(e) => { if (e.key === 'Enter') loadTree(treePrefix, depth) }} />
          </div>
          <Select value={depth} onChange={setDepth} label="levels" options={[2, 3, 4, 5, 6].map((d) => [String(d), `${d} levels`])} />
          <Button variant="secondary" onClick={() => loadTree(treePrefix, depth)} disabled={busy}>Show subtree</Button>
          <span className="mx-1 hidden h-6 w-px bg-white/10 sm:block" />
          <Button variant="secondary" onClick={() => traverse('dfs')} disabled={busy || !tree}>Animate DFS (recursive)</Button>
          <Button variant="secondary" onClick={() => traverse('bfs')} disabled={busy || !tree}>Animate BFS (queue)</Button>
          {(walk || trace.length > 0) && (
            <Button variant="ghost" onClick={clearPlayback} title="Stop the animation and clear the highlights">Clear highlights</Button>
          )}
        </div>

        <div className="grid min-w-0 gap-4 xl:grid-cols-[minmax(0,1fr)_300px]">
          <div className="min-w-0">
            <TrieTree tree={tree?.view} highlight={highlight} current={current}
                      stepKey={walk ? orderStep : traceStep} unreached={unreached} />
            <Legend traversal={!!walk} />
          </div>
          <ViewFacts tree={tree} drawn={drawn} walk={walk} animated={animated} orderStep={orderStep} unreached={unreached} />
        </div>

        {walk && (
          <OrderPanel walk={walk} animated={animated} step={orderStep} drawn={drawn} depth={tree?.depth}
                      onReplay={() => setOrderStep(0)} />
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
  const positive = { insert: data.inserted, search: data.found, starts: data.found, delete: data.deleted }[kind]
  return (
    <div className="fade-up mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-xl border border-white/[0.06] bg-ink-950/40 px-4 py-3 text-sm">
      <span className={`h-2 w-2 shrink-0 rounded-full ${positive ? 'bg-mint' : 'bg-state-rose'}`} aria-hidden="true" />
      <span className="text-ivory">{text}</span>
      <span className="text-faint">·</span>
      <span className="font-mono text-gold">{fmt.us(data.elapsed_us)}</span>
      <span className="text-faint">(incl. trace recording)</span>
    </div>
  )
}

// Every recorded step, in order. The list wraps inside its own scroll area, never widening the page.
function TracePanel({ trace, step, drawn, budget, onReplay }) {
  const notDrawn = trace.filter(([, path]) => !drawn.has(path)).length
  return (
    <div className="mt-4 rounded-xl border border-white/[0.06] bg-ink-950/35 p-3">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-muted">
        <span>
          Execution trace · step <span className="font-mono text-ivory">{Math.max(0, step + 1)}</span> / <span className="font-mono">{trace.length}</span>
          {step >= trace.length - 1 && <span className="ml-2 text-mint">complete</span>}
        </span>
        <button className="focus-ring rounded px-1.5 py-0.5 text-gold hover:underline" onClick={onReplay}>replay</button>
      </div>
      <ol className="flex max-h-40 flex-wrap gap-1.5 overflow-y-auto pr-1">
        {trace.map(([event, path], i) => {
          const off = !drawn.has(path)
          const state = i > step ? 'opacity-30' : i === step ? 'ring-1 ring-gold/70' : ''
          return (
            <li key={i}
                className={`flex items-center gap-1.5 rounded-md border px-2 py-[3px] font-mono text-[11.5px] text-ivory/90 transition-opacity duration-200 ${off ? 'border-dashed border-white/15' : 'border-white/[0.07] bg-ink-800/50'} ${state}`}
                title={`${EVENT_STYLES[event].label}${off ? ' · this node is not part of the drawn view' : ''}`}>
              <span className="h-2 w-2 rounded-full" style={{ background: EVENT_STYLES[event].fill }} aria-hidden="true" />
              <span className="text-faint">{i + 1}.</span> {event} “{path}”
            </li>
          )
        })}
      </ol>
      {notDrawn > 0 && budget && (
        <p className="mt-2 text-[11px] text-faint">
          {notDrawn} of {trace.length} steps refer to a node that is not drawn (dashed): a missing child or a pruned node no longer
          exists, and any other node lies outside the drawn view (above its root or beyond its {budget}-node budget).
        </p>
      )}
    </div>
  )
}

// What is drawn versus what Python returned — kept explicit so the drawing is never mistaken for the whole result.
function ViewFacts({ tree, drawn, walk, animated, orderStep, unreached }) {
  if (!tree) return <div className="glass-quiet rounded-xl p-4 text-sm text-muted">No node exists for this prefix.</div>
  const hidden = hiddenTotal(tree.view)
  const capped = walk && walk.nodes.length >= TRAVERSE_NODES
  const ends = walk ? walk.nodes.filter((n) => n.is_end).length : 0
  return (
    <aside className="glass-quiet flex flex-col gap-3 rounded-xl p-4 text-[12.5px]">
      <div>
        <div className="mb-2 text-[11px] font-medium text-muted">Drawn view · GET /api/tree</div>
        <Fact k="Rooted at" v={`“${label(tree.view.path)}”`} />
        <Fact k="Depth" v={`${tree.depth} levels`} />
        <Fact k="Nodes drawn" v={`${fmt.int(drawn.size)} of max ${tree.budget}`} />
        <Fact k="Children not drawn (+n)" v={fmt.int(hidden)} />
        <p className="mt-1.5 text-[11px] leading-4 text-faint">
          Python fills the view breadth-first until the node budget or the depth limit is reached; “+n” counts the real children left out.
        </p>
      </div>
      {walk && (
        <div className="border-t hairline pt-3">
          <div className="mb-2 text-[11px] font-medium text-muted">{walk.kind.toUpperCase()} · GET /api/traverse</div>
          <Fact k="Nodes returned by Python" v={fmt.int(walk.nodes.length)} />
          <Fact k="Word ends among them" v={fmt.int(ends)} />
          <Fact k="Python time" v={fmt.us(walk.elapsed_us)} />
          <Fact k="Drawn and animated" v={`${Math.max(0, orderStep + 1)} / ${fmt.int(animated.length)}`} />
          <Fact k="Returned, not drawn" v={fmt.int(walk.nodes.length - animated.length)} />
          <Fact k="Drawn, not returned" v={fmt.int(unreached.size)} />
          {capped && (
            <p className="mt-1.5 rounded-lg border border-gold/20 bg-gold/[0.05] px-2.5 py-2 text-[11px] leading-4 text-gold/90">
              Python stopped at the request limit of {TRAVERSE_NODES} nodes (max_nodes), so this is the first part of the {walk.kind.toUpperCase()} order
              {unreached.size > 0
                ? `; the ${fmt.int(unreached.size)} drawn nodes marked with a dashed ring come later in that order and are not animated.`
                : ', which may continue beyond it.'}
            </p>
          )}
        </div>
      )}
    </aside>
  )
}

function Fact({ k, v }) {
  return (
    <div className="flex items-baseline justify-between gap-3 py-0.5">
      <span className="text-muted">{k}</span>
      <span className="text-right font-mono tabular-nums text-ivory">{v}</span>
    </div>
  )
}

// The complete order returned by Python. Drawn nodes light up as the animation reaches them; the
// others stay listed (dimmed) so the drawing is never presented as the whole traversal.
function OrderPanel({ walk, animated, step, drawn, depth, onReplay }) {
  const reachedIndex = animated[step]?.i ?? -1
  const done = step >= animated.length - 1
  const list = useRef(null)
  useEffect(() => {
    const box = list.current
    const el = box?.querySelector('[data-current="true"]')
    if (!box || !el) return
    const top = el.offsetTop - box.offsetTop
    if (top < box.scrollTop || top > box.scrollTop + box.clientHeight - 24) box.scrollTop = top - box.clientHeight / 2
  }, [reachedIndex])
  return (
    <div className="mt-4 rounded-xl border border-white/[0.06] bg-ink-950/35 p-3">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-muted">
        <span>
          {walk.kind.toUpperCase()} order returned by Python · position <span className="font-mono text-ivory">{reachedIndex + 1}</span> / <span className="font-mono">{walk.nodes.length}</span>
          {done && <span className="ml-2 text-mint">animation complete</span>}
        </span>
        <span className="flex items-center gap-3">
          <span className="hidden items-center gap-1 sm:flex"><i className="h-2 w-2 rounded-full bg-state-cyan" />drawn</span>
          <span className="hidden items-center gap-1 sm:flex"><i className="h-2 w-2 rounded-full border border-dashed border-muted" />not drawn</span>
          <button className="focus-ring rounded px-1.5 py-0.5 text-gold hover:underline" onClick={onReplay}>replay</button>
        </span>
      </div>
      <p ref={list} className="relative max-h-44 overflow-y-auto pr-1 font-mono text-[11.5px] leading-6">
        {walk.nodes.map((n, i) => {
          const isDrawn = drawn.has(n.path)
          const isCurrent = i === reachedIndex
          const passed = i <= reachedIndex
          const tone = isCurrent
            ? 'bg-gold/20 text-[#f6ebcb] ring-1 ring-gold/60'
            : isDrawn ? (passed ? 'text-state-cyan' : 'text-ivory/35') : (passed ? 'text-muted/80' : 'text-faint/60')
          return (
            <span key={i}>
              {i > 0 && <span className="text-faint/50"> → </span>}
              <span data-current={isCurrent || undefined}
                    className={`rounded px-0.5 ${tone} ${isDrawn ? '' : 'underline decoration-dotted decoration-white/25 underline-offset-4'}`}
                    title={`#${i + 1} · depth ${n.depth}${n.is_end ? ' · word end' : ''}${isDrawn ? '' : ' · not drawn'}`}>
                {label(n.path)}{n.is_end && '•'}
              </span>
            </span>
          )
        })}
      </p>
      {walk.nodes.length > animated.length && (
        <p className="mt-2 text-[11px] text-faint">
          Python visited {fmt.int(walk.nodes.length)} nodes down to depth {depth}; the {animated.length} drawn ones are animated in that order.
        </p>
      )}
    </div>
  )
}

function Legend({ traversal }) {
  return (
    <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1.5 text-[11px] text-muted">
      <span className="flex items-center gap-1.5"><i className="h-2.5 w-2.5 rounded-full border-[1.5px] border-gold bg-ink-800 outline outline-1 outline-offset-1 outline-gold/40" />word end</span>
      {Object.entries(EVENT_STYLES).map(([key, { fill, label: text }]) => (
        <span key={key} className="flex items-center gap-1.5"><i className="h-2.5 w-2.5 rounded-full" style={{ background: fill }} />{text}</span>
      ))}
      <span className="flex items-center gap-1.5"><i className="rounded-full border border-muted/40 px-1 font-mono text-[9px] not-italic leading-3">+n</i>= children not drawn</span>
      {traversal && (
        <span className="flex items-center gap-1.5"><i className="h-2.5 w-2.5 rounded-full border border-dashed border-muted" />drawn, not in the returned order</span>
      )}
    </div>
  )
}
