// Graph workspace for the subtree exported by GET /api/tree.
// Layout and view only: no Trie logic runs in the browser. Every node and edge drawn here is a
// node / parent→child link of the exported view; highlights come from real Python traces.
import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react'

export const EVENT_STYLES = {
  visit: { fill: '#84c3cf', label: 'visited' },
  create: { fill: '#8fd1b0', label: 'created' },
  mark: { fill: '#a99bd6', label: 'marked as word end' },
  exists: { fill: '#d4c29a', label: 'already present' },
  miss: { fill: '#d58d9b', label: 'missing child' },
  unmark: { fill: '#d6a274', label: 'word end cleared' },
  prune: { fill: '#c06a7e', label: 'pruned' },
  current: { fill: '#f6ebcb', label: 'current step' },
}

const R = 14
const GEOMETRY = {
  tb: { slot: 36, level: 84, sub: 46 }, // top → bottom: siblings side by side, depth downwards
  lr: { slot: 32, level: 120, sub: 70 }, // left → right: depth to the right, siblings stacked
}
const WRAPS = [Infinity, 18, 12, 8, 6, 4] // longest run of sibling leaves kept on one line
const PAD = 66
const MIN_K = 0.12
const MAX_K = 3
const READABLE_K = 0.42 // the default view never shrinks text below this scale; pan for the rest
const GOLD = '#d4c29a'

const mix = (hex, other, t) => {
  const a = parseInt(hex.slice(1), 16)
  const b = parseInt(other.slice(1), 16)
  const ch = (s) => Math.round(((a >> s) & 255) * (1 - t) + ((b >> s) & 255) * t)
  return `#${((1 << 24) | (ch(16) << 16) | (ch(8) << 8) | ch(0)).toString(16).slice(1)}`
}

// Tidy hierarchical layout in abstract units. Each leaf gets its own slot and a parent sits centred
// over its children, so nodes never overlap and the real parent→child structure is kept.
// Wide fan-outs: a run of more than `wrap` consecutive sibling leaves is folded into a few
// sub-rows inside its depth band (`sub`), so a flat level does not stretch into one endless line.
// A node whose children were cut off by the view budget gets extra room for its "+n" marker.
function slots(tree, wrap) {
  const nodes = []
  const edges = []
  const rows = [1]
  let next = 0
  function place(node, depth) {
    const kids = []
    let run = []
    const flush = () => {
      if (!run.length) return
      const lines = run.length > wrap ? Math.ceil(run.length / wrap) : 1
      const cols = Math.ceil(run.length / lines)
      run.forEach((child, i) => {
        const leaf = { ...child, s: next + (i % cols), sub: Math.floor(i / cols), depth: depth + 1, leaf: true }
        nodes.push(leaf)
        kids.push(leaf)
      })
      rows[depth + 1] = Math.max(rows[depth + 1] ?? 1, lines)
      next += cols
      run = []
    }
    node.children.forEach((child) => {
      if (child.children.length) {
        flush()
        kids.push(place(child, depth + 1))
      } else run.push(child)
    })
    flush()
    let s
    if (kids.length) {
      const ss = kids.map((k) => k.s)
      s = (Math.min(...ss) + Math.max(...ss)) / 2
    } else s = next++
    const placed = { ...node, s, sub: 0, depth, leaf: kids.length === 0 }
    kids.forEach((child) => edges.push([placed, child]))
    if (!placed.leaf && node.hidden > 0) next += 0.75
    nodes.push(placed) // parents after children: the root is last
    return placed
  }
  place(tree, 0)
  const maxDepth = Math.max(...nodes.map((n) => n.depth))
  for (let d = 0; d <= maxDepth; d++) rows[d] = rows[d] ?? 1
  return { nodes, edges, rows, maxDepth, wrapped: rows.some((r) => r > 1) }
}

function geometry(tree, orient, wrap) {
  const base = slots(tree, wrap)
  const { slot, level, sub } = GEOMETRY[orient]
  // Every depth band starts `level` after the last sub-row of the previous one: constant spacing between levels.
  const band = [0]
  for (let d = 1; d <= base.maxDepth; d++) band[d] = band[d - 1] + (base.rows[d - 1] - 1) * sub + level
  const nodes = base.nodes.map((n) => {
    const along = n.s * slot
    const across = band[n.depth] + n.sub * sub
    return orient === 'tb' ? { ...n, x: along, y: across } : { ...n, x: across, y: along }
  })
  const byPath = new Map(nodes.map((n) => [n.path, n]))
  const edges = base.edges.map(([a, b]) => [byPath.get(a.path), byPath.get(b.path)])
  // Content bounds plus room for the root label and the "+n" markers.
  const xs = nodes.map((n) => n.x)
  const ys = nodes.map((n) => n.y)
  const box = { x: Math.min(...xs) - PAD - (orient === 'lr' ? 40 : 0), y: Math.min(...ys) - PAD - (orient === 'tb' ? 10 : 0) }
  box.w = Math.max(...xs) + PAD - box.x + (orient === 'lr' ? 24 : 0)
  box.h = Math.max(...ys) + PAD - box.y + (orient === 'tb' ? 12 : 0)
  return { nodes, edges, box, orient, wrapped: base.wrapped }
}

function edgePath(a, b, orient) {
  if (orient === 'tb') {
    const y1 = a.y + R
    const y2 = b.y - R
    const m = Math.min(y1 + 42, (y1 + y2) / 2)
    return `M${a.x},${y1} C${a.x},${m} ${b.x},${m} ${b.x},${y2}`
  }
  const x1 = a.x + R
  const x2 = b.x - R
  const m = Math.min(x1 + 60, (x1 + x2) / 2)
  return `M${x1},${a.y} C${m},${a.y} ${m},${b.y} ${x2},${b.y}`
}

const fitView = (box, cw, ch, minK, maxK) => {
  const k = Math.min(maxK, Math.max(minK, Math.min(cw / box.w, ch / box.h)))
  const tx = box.w * k <= cw ? (cw - box.w * k) / 2 - box.x * k : -box.x * k + 8
  const ty = box.h * k <= ch ? (ch - box.h * k) / 2 - box.y * k : -box.y * k + 8
  return { k, tx, ty }
}
const fitScale = (box, cw, ch) => Math.min(1.25, cw / box.w, ch / box.h)

/**
 * tree       exported view ({char, path, is_end, count, children, hidden})
 * highlight  path → event key (EVENT_STYLES)
 * current    path of the step being played, or null
 * stepKey    changes on every playback step (restarts the travelling light)
 * unreached  paths drawn here but absent from the returned traversal order
 */
export default function TrieTree({ tree, highlight = {}, current = null, stepKey = 0, unreached = null }) {
  const uid = useId().replace(/:/g, '')
  const box = useRef(null)
  const [size, setSize] = useState({ w: 0, h: 0 })
  const [mode, setMode] = useState('auto')
  const [view, setView] = useState({ k: 1, tx: 0, ty: 0 })
  const [moved, setMoved] = useState(false)
  const [dragging, setDragging] = useState(false)
  const drag = useRef(null)

  useLayoutEffect(() => {
    const el = box.current
    if (!el) return
    const ro = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect
      setSize((s) => (Math.abs(s.w - width) < 1 && Math.abs(s.h - height) < 1 ? s : { w: width, h: height }))
    })
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const graph = useMemo(() => {
    if (!tree) return null
    const orients = mode === 'auto' ? ['tb', 'lr'] : [mode]
    if (!size.w) return geometry(tree, orients[0], Infinity)
    // The orientation and leaf wrapping that show the whole tree at the largest scale; a candidate
    // must be clearly better (8 %) to replace a simpler one listed before it.
    let best = null
    let bestK = 0
    for (const wrap of WRAPS) {
      for (const orient of orients) {
        const candidate = geometry(tree, orient, wrap)
        const k = fitScale(candidate.box, size.w, size.h)
        if (!best || k > bestK * 1.08) { best = candidate; bestK = k }
      }
    }
    return best
  }, [tree, mode, size.w, size.h])

  const resetView = useCallback(() => {
    if (!graph || !size.w) return
    setView(fitView(graph.box, size.w, size.h, READABLE_K, 1.25))
    setMoved(false)
  }, [graph, size.w, size.h])

  // New tree, new orientation or a resized workspace: re-fit unless the user has navigated.
  useEffect(() => { setMoved(false) }, [tree, mode])
  useEffect(() => { if (!moved) resetView() }, [resetView, moved])

  const zoomAt = useCallback((factor, cx, cy) => {
    setView((v) => {
      const k = Math.min(MAX_K, Math.max(MIN_K, v.k * factor))
      return { k, tx: cx - (cx - v.tx) * (k / v.k), ty: cy - (cy - v.ty) * (k / v.k) }
    })
    setMoved(true)
  }, [])

  // Pinch or Ctrl/⌘ + wheel zooms around the pointer; a plain wheel keeps scrolling the page.
  useEffect(() => {
    const el = box.current
    if (!el) return
    const onWheel = (e) => {
      if (!e.ctrlKey && !e.metaKey) return
      e.preventDefault()
      const r = el.getBoundingClientRect()
      zoomAt(Math.exp(-e.deltaY * 0.0022), e.clientX - r.left, e.clientY - r.top)
    }
    el.addEventListener('wheel', onWheel, { passive: false })
    return () => el.removeEventListener('wheel', onWheel)
  }, [zoomAt])

  // Keep the step being played inside the workspace.
  const nodeByPath = useMemo(() => new Map((graph?.nodes ?? []).map((n) => [n.path, n])), [graph])
  useEffect(() => {
    const n = current && nodeByPath.get(current)
    if (!n || !size.w || drag.current) return
    // Pan only as far as needed to bring a node that is actually off-screen back into view.
    setView((v) => {
      const m = (R + 10) * v.k + 8
      const sx = v.tx + n.x * v.k
      const sy = v.ty + n.y * v.k
      const dx = sx < m ? m - sx : sx > size.w - m ? size.w - m - sx : 0
      const dy = sy < m ? m - sy : sy > size.h - m ? size.h - m - sy : 0
      return dx || dy ? { ...v, tx: v.tx + dx, ty: v.ty + dy } : v
    })
  }, [current, nodeByPath, size.w, size.h])

  function onPointerDown(e) {
    if (e.button !== 0) return
    drag.current = { x: e.clientX, y: e.clientY, tx: view.tx, ty: view.ty }
    e.currentTarget.setPointerCapture(e.pointerId)
    setDragging(true)
  }
  function onPointerMove(e) {
    const d = drag.current
    if (!d) return
    setView((v) => ({ ...v, tx: d.tx + e.clientX - d.x, ty: d.ty + e.clientY - d.y }))
    setMoved(true)
  }
  function onPointerUp() {
    drag.current = null
    setDragging(false)
  }
  function onKeyDown(e) {
    const step = 48
    const pan = { ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] }[e.key]
    if (pan) {
      e.preventDefault()
      setView((v) => ({ ...v, tx: v.tx + pan[0], ty: v.ty + pan[1] }))
      setMoved(true)
    } else if (e.key === '+' || e.key === '=') { e.preventDefault(); zoomAt(1.2, size.w / 2, size.h / 2) }
    else if (e.key === '-' || e.key === '_') { e.preventDefault(); zoomAt(1 / 1.2, size.w / 2, size.h / 2) }
    else if (e.key === '0') { e.preventDefault(); resetView() }
  }
  const fitAll = () => {
    if (!graph || !size.w) return
    setView(fitView(graph.box, size.w, size.h, MIN_K, 1.25))
    setMoved(true)
  }

  const lit = (path) => highlight[path]
  const color = (event) => EVENT_STYLES[event].fill
  const edgeKeys = Object.keys(EVENT_STYLES)

  return (
    <div className="stage relative overflow-hidden rounded-xl">
      <div
        ref={box}
        tabIndex={0}
        role="group"
        aria-label="Trie subtree graph. Drag or use the arrow keys to pan; plus and minus zoom; 0 resets the view."
        onKeyDown={onKeyDown}
        className={`focus-ring relative h-[clamp(360px,60vh,640px)] w-full touch-none select-none outline-none ${dragging ? 'cursor-grabbing' : 'cursor-grab'}`}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
      >
        {!graph && (
          <div className="absolute inset-0 grid place-items-center">
            <p className="text-sm text-muted">No node exists for this prefix.</p>
          </div>
        )}
        {graph && size.w > 0 && (
          <svg width={size.w} height={size.h} className="absolute inset-0 block" role="img"
               aria-label={`Subtree below “${tree.path || '(root)'}”: ${graph.nodes.length} nodes drawn`}>
            <defs>
              <radialGradient id={`${uid}-base`} cx="38%" cy="30%" r="75%">
                <stop offset="0%" stopColor="#36595a" />
                <stop offset="55%" stopColor="#152b2c" />
                <stop offset="100%" stopColor="#0a1616" />
              </radialGradient>
              {edgeKeys.map((key) => (
                <radialGradient key={key} id={`${uid}-lit-${key}`} cx="38%" cy="30%" r="80%">
                  <stop offset="0%" stopColor={mix(color(key), '#ffffff', 0.4)} />
                  <stop offset="60%" stopColor={color(key)} />
                  <stop offset="100%" stopColor={mix(color(key), '#050909', 0.35)} />
                </radialGradient>
              ))}
              <filter id={`${uid}-glow`} x="-100%" y="-100%" width="300%" height="300%">
                <feGaussianBlur stdDeviation="5" />
              </filter>
              <filter id={`${uid}-soft`} x="-20%" y="-20%" width="140%" height="140%">
                <feGaussianBlur stdDeviation="1.6" />
              </filter>
            </defs>
            <g style={{
              transform: `translate(${view.tx}px, ${view.ty}px) scale(${view.k})`,
              transformOrigin: '0 0',
              transition: dragging ? 'none' : 'transform 240ms cubic-bezier(0.2, 0.8, 0.2, 1)',
            }}>
              {/* Root label: the prefix this view is rooted at. */}
              {(() => {
                const root = graph.nodes[graph.nodes.length - 1]
                return graph.orient === 'tb'
                  ? <text x={root.x} y={root.y - R - 12} textAnchor="middle" className="font-mono" fontSize="11" fill={GOLD} opacity="0.85">{`“${root.path || '(root)'}”`}</text>
                  : <text x={root.x - R - 10} y={root.y + 4} textAnchor="end" className="font-mono" fontSize="11" fill={GOLD} opacity="0.85">{`“${root.path || '(root)'}”`}</text>
              })()}

              {/* Base connections. */}
              <g fill="none" stroke="#a6d8ca" strokeOpacity="0.17" strokeWidth="1.1">
                {graph.edges.map(([a, b]) => <path key={b.path} d={edgePath(a, b, graph.orient)} />)}
              </g>

              {/* Connections into nodes reached by the replayed Python steps. */}
              <g fill="none" strokeLinecap="round">
                {graph.edges.map(([a, b]) => {
                  const event = lit(b.path)
                  if (!event) return null
                  const d = edgePath(a, b, graph.orient)
                  return (
                    <g key={`${b.path}-${event}`}>
                      <path d={d} stroke={color(event)} strokeOpacity="0.35" strokeWidth="4" filter={`url(#${uid}-soft)`} />
                      <path d={d} pathLength="100" stroke={color(event)} strokeOpacity="0.9" strokeWidth="1.5" className="edge-draw" />
                    </g>
                  )
                })}
                {current && nodeByPath.has(current) && (() => {
                  const edge = graph.edges.find(([, b]) => b.path === current)
                  if (!edge) return null
                  return (
                    <path key={`${current}-${stepKey}`} d={edgePath(edge[0], edge[1], graph.orient)} pathLength="100"
                          stroke="#fff6dc" strokeWidth="2.6" className="edge-light" />
                  )
                })()}
              </g>

              {/* Markers for children the view budget or depth limit left out (the API's `hidden`). */}
              <g className="font-mono" fontSize="9.5">
                {graph.nodes.filter((n) => n.hidden > 0).map((n) => {
                  const label = `+${n.hidden}`
                  const w = label.length * 5.9 + 8
                  let lx, ly, stub = null
                  if (n.leaf) {
                    if (graph.orient === 'tb') {
                      stub = `M${n.x},${n.y + R + 1} L${n.x},${n.y + R + 5}`
                      lx = n.x - w / 2; ly = n.y + R + 5
                    } else {
                      stub = `M${n.x + R + 1},${n.y} L${n.x + R + 6},${n.y}`
                      lx = n.x + R + 6; ly = n.y - 6.5
                    }
                  } else if (graph.orient === 'tb') {
                    lx = n.x + R + 3; ly = n.y - 6.5
                  } else {
                    lx = n.x - w / 2; ly = n.y + R + 3
                  }
                  return (
                    <g key={n.path}>
                      <title>{`${n.hidden} child node(s) of “${n.path || '(root)'}” not drawn`}</title>
                      {stub && <path d={stub} stroke="#879b98" strokeOpacity="0.55" strokeDasharray="2 2.5" fill="none" />}
                      <rect x={lx} y={ly} width={w} height="13" rx="6.5" fill="#091313" stroke="#879b98" strokeOpacity="0.35" strokeWidth="0.8" />
                      <text x={lx + w / 2} y={ly + 9.4} textAnchor="middle" fill="#9fb2ae">{label}</text>
                    </g>
                  )
                })}
              </g>

              {/* Nodes. */}
              {graph.nodes.map((n) => {
                const event = lit(n.path)
                const isCurrent = event === 'current'
                const missed = unreached?.has(n.path)
                return (
                  <g key={n.path} transform={`translate(${n.x},${n.y})`}>
                    <title>{`“${n.path || '(root)'}” · ${n.count} word(s) below${n.is_end ? ' · word end' : ''}${event ? ` · ${EVENT_STYLES[event].label}` : ''}${missed ? ' · not in the returned traversal order' : ''}`}</title>
                    {event && (
                      <circle key={`h-${event}`} r={R + 7} fill={color(event)} opacity={isCurrent ? 0.42 : 0.2}
                              filter={`url(#${uid}-glow)`} className="node-in" />
                    )}
                    {isCurrent && <circle r={R + 5} fill="none" stroke={color(event)} strokeWidth="1.4" className="node-pulse" />}
                    <circle r={R} fill={`url(#${uid}-base)`}
                            stroke={n.is_end ? GOLD : '#a6d8ca'} strokeOpacity={n.is_end ? 0.95 : 0.3}
                            strokeWidth={n.is_end ? 1.6 : 1} />
                    {n.is_end && <circle r={R + 3.5} fill="none" stroke={GOLD} strokeOpacity="0.45" strokeWidth="0.8" />}
                    {event && <circle key={`f-${event}`} r={R - 0.8} fill={`url(#${uid}-lit-${event})`} className="node-in" />}
                    {missed && !event && (
                      <circle r={R + 3.5} fill="none" stroke="#879b98" strokeOpacity="0.7" strokeWidth="1" strokeDasharray="2.5 2.5" />
                    )}
                    {/* Glass highlight on top of every node. */}
                    <ellipse cx={-R * 0.25} cy={-R * 0.5} rx={R * 0.55} ry={R * 0.28} fill="#ffffff" opacity={event ? 0.28 : 0.08} />
                    <text textAnchor="middle" dy="4.6" className="font-mono" fontSize="13" fontWeight="600"
                          fill={event ? '#071010' : '#e5eae6'}>{n.char}</text>
                  </g>
                )
              })}
            </g>
          </svg>
        )}
      </div>

      {/* View controls. */}
      {graph && (
        <div className="pointer-events-none absolute inset-x-3 top-3 flex flex-wrap items-start justify-between gap-2">
          <div className="pointer-events-auto glass-quiet flex items-center rounded-lg p-0.5 text-[11px]" role="radiogroup" aria-label="Layout">
            {[['auto', 'Auto'], ['tb', 'Top-down'], ['lr', 'Left-right']].map(([id, text]) => (
              <button key={id} role="radio" aria-checked={mode === id} onClick={() => setMode(id)}
                className={`focus-ring rounded-md px-2 py-1 transition-colors ${mode === id ? 'bg-gold/15 text-gold' : 'text-muted hover:text-ivory'}`}>
                {text}{id === 'auto' && mode === 'auto' && <span className="ml-1 text-faint">· {graph.orient === 'tb' ? 'top-down' : 'left-right'}</span>}
              </button>
            ))}
          </div>
          <div className="pointer-events-auto glass-quiet flex items-center rounded-lg p-0.5 text-[11px]">
            <ViewButton label="Zoom out" onClick={() => zoomAt(1 / 1.25, size.w / 2, size.h / 2)}>−</ViewButton>
            <span className="w-11 text-center font-mono tabular-nums text-muted" aria-live="polite">{Math.round(view.k * 100)}%</span>
            <ViewButton label="Zoom in" onClick={() => zoomAt(1.25, size.w / 2, size.h / 2)}>+</ViewButton>
            <span className="mx-0.5 h-4 w-px bg-white/10" />
            <ViewButton label="Fit the whole subtree" onClick={fitAll}>Fit</ViewButton>
            <ViewButton label="Reset view" onClick={resetView}>Reset</ViewButton>
          </div>
        </div>
      )}
      {graph && (
        <p className="pointer-events-none absolute bottom-2.5 left-3 hidden text-[10.5px] text-faint sm:block">
          Drag to pan · pinch or Ctrl/⌘ + scroll to zoom · arrow keys, + / − and 0 when focused
        </p>
      )}
    </div>
  )
}

function ViewButton({ label, onClick, children }) {
  return (
    <button type="button" aria-label={label} title={label} onClick={onClick}
      className="focus-ring min-w-7 rounded-md px-2 py-1 font-medium text-ivory/85 transition-colors hover:bg-white/[0.06] hover:text-ivory">
      {children}
    </button>
  )
}
