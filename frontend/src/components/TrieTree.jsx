// Draws the subtree exported by GET /api/tree. Layout only: no Trie logic runs in the browser.
const GAP_X = 38
const GAP_Y = 62
const RADIUS = 15

export const EVENT_STYLES = {
  visit: { fill: '#0ea5e9', label: 'visited' },
  create: { fill: '#10b981', label: 'created' },
  mark: { fill: '#8b5cf6', label: 'marked as word end' },
  exists: { fill: '#f59e0b', label: 'already present' },
  miss: { fill: '#f43f5e', label: 'missing child' },
  unmark: { fill: '#f97316', label: 'word end cleared' },
  prune: { fill: '#e11d48', label: 'pruned' },
  current: { fill: '#facc15', label: 'current step' },
}

function layout(tree) {
  const nodes = []
  const edges = []
  let nextLeaf = 0
  function place(node, depth) {
    const children = node.children.map((child) => place(child, depth + 1))
    const x = children.length ? (children[0].x + children[children.length - 1].x) / 2 : nextLeaf++
    const positioned = { ...node, x, depth }
    children.forEach((child) => edges.push([positioned, child]))
    nodes.push(positioned)
    return positioned
  }
  place(tree, 0)
  const maxDepth = Math.max(...nodes.map((n) => n.depth))
  return { nodes, edges, width: Math.max(nextLeaf, 1), maxDepth }
}

export default function TrieTree({ tree, highlight = {} }) {
  if (!tree) return <p className="text-sm text-slate-500">No node exists for this prefix.</p>
  const { nodes, edges, width, maxDepth } = layout(tree)
  const px = (n) => 30 + n.x * GAP_X
  const py = (n) => 30 + n.depth * GAP_Y
  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-950">
      <svg width={60 + (width - 1) * GAP_X} height={60 + maxDepth * GAP_Y} className="block">
        {edges.map(([a, b]) => (
          <line key={b.path} x1={px(a)} y1={py(a)} x2={px(b)} y2={py(b)} stroke="#94a3b8" strokeWidth="1.5" />
        ))}
        {nodes.map((n) => {
          const event = highlight[n.path]
          return (
            <g key={n.path} transform={`translate(${px(n)},${py(n)})`}>
              <title>{`“${n.path || '(root)'}” · ${n.count} word(s) below${n.is_end ? ' · word end' : ''}`}</title>
              <circle r={RADIUS} fill={event ? EVENT_STYLES[event].fill : n.is_end ? '#d1fae5' : '#ffffff'}
                      stroke={n.is_end ? '#059669' : '#64748b'} strokeWidth={n.is_end ? 3 : 1.5} />
              <text textAnchor="middle" dy="5" fontFamily="ui-monospace, monospace" fontSize="14"
                    fill={event ? '#ffffff' : '#0f172a'}>{n.char}</text>
              {n.hidden > 0 && (
                <text x={RADIUS + 3} y={RADIUS + 10} fontSize="10" fill="#64748b">+{n.hidden}</text>
              )}
            </g>
          )
        })}
      </svg>
    </div>
  )
}
