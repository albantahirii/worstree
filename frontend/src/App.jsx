import { useCallback, useEffect, useRef, useState } from 'react'
import { api, fmt } from './api'
import AlgorithmsPanel from './components/AlgorithmsPanel'
import AutocompletePanel from './components/AutocompletePanel'
import BenchmarkPanel from './components/BenchmarkPanel'
import ScenarioTable from './components/ScenarioTable'
import StructurePanel from './components/StructurePanel'
import TrieExplorer from './components/TrieExplorer'

const TABS = [
  ['autocomplete', 'Autocomplete', 'S06–S08, S13'],
  ['explorer', 'Trie explorer', 'S01–S04, S14'],
  ['algorithms', 'Algorithms', 'S09–S12'],
  ['structure', 'Dictionary & memory', 'S05, S15'],
  ['benchmarks', 'Benchmarks', 'S16'],
  ['scenarios', 'Scenarios', 'S01–S16'],
]

function Mark() {
  // A small prefix tree: one root, two branches, one word end in champagne.
  return (
    <svg viewBox="0 0 32 32" className="h-9 w-9 shrink-0" aria-hidden="true">
      <defs>
        <linearGradient id="mark-edge" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#d4c29a" />
          <stop offset="1" stopColor="#a6d8ca" stopOpacity="0.55" />
        </linearGradient>
      </defs>
      <rect x="0.5" y="0.5" width="31" height="31" rx="9" fill="#0d1d1d" stroke="#d4c29a" strokeOpacity="0.35" />
      <path d="M16 9 C16 13 10 13 10 18 M16 9 C16 13 22 13 22 18 M22 18 C22 21 19 21 19 24 M22 18 C22 21 25 21 25 24"
            fill="none" stroke="url(#mark-edge)" strokeWidth="1.3" strokeLinecap="round" />
      <circle cx="16" cy="8.5" r="2.4" fill="#d4c29a" />
      <circle cx="10" cy="19" r="2" fill="#193638" stroke="#a6d8ca" strokeWidth="1" />
      <circle cx="22" cy="18.5" r="2" fill="#193638" stroke="#a6d8ca" strokeWidth="1" />
      <circle cx="19" cy="24.5" r="1.7" fill="#193638" stroke="#a6d8ca" strokeWidth="0.9" />
      <circle cx="25" cy="24.5" r="1.7" fill="#d4c29a" />
    </svg>
  )
}

export default function App() {
  const [tab, setTab] = useState('autocomplete')
  const [info, setInfo] = useState(null)
  const [offline, setOffline] = useState(false)
  const tabRefs = useRef({})

  const refreshInfo = useCallback(() => {
    api('/info').then(({ data }) => { setInfo(data); setOffline(false) }).catch(() => setOffline(true))
  }, [])
  useEffect(refreshInfo, [refreshInfo])

  // Arrow keys move between tabs (WAI-ARIA tabs pattern).
  function onTabKey(event) {
    const i = TABS.findIndex(([id]) => id === tab)
    const next = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: TABS.length - 1 }[event.key]
    if (next === undefined) return
    event.preventDefault()
    const id = TABS[(next + TABS.length) % TABS.length][0]
    setTab(id)
    tabRefs.current[id]?.focus()
  }

  return (
    <div className="min-h-screen overflow-x-clip text-ivory">
      <header className="sticky top-0 z-30 border-b border-white/[0.05] bg-ink-950/70 backdrop-blur-xl">
        <div className="mx-auto flex max-w-[1360px] flex-wrap items-center justify-between gap-x-6 gap-y-3 px-4 pt-4 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <Mark />
            <div className="min-w-0">
              <h1 className="text-xl font-semibold tracking-tight text-ivory">Worstree</h1>
              <p className="text-[12.5px] text-muted">Trie (prefix tree) — every result below is computed by the Python engine</p>
            </div>
          </div>
          {info && (
            <p className="glass-quiet flex flex-wrap items-center gap-x-2 gap-y-0.5 whitespace-nowrap rounded-full px-3 py-1.5 font-mono text-[11.5px] text-muted">
              <span className="live-dot h-1.5 w-1.5 rounded-full bg-mint" aria-hidden="true" />
              <span className="text-ivory/90">{info.dictionary}</span>
              <span className="text-faint">·</span>
              <span><span className="text-gold">{fmt.int(info.words)}</span> words</span>
              <span className="text-faint">·</span>
              <span><span className="text-mint">{fmt.int(info.nodes)}</span> nodes</span>
            </p>
          )}
        </div>
        <nav className="mx-auto max-w-[1360px] px-4 sm:px-6" aria-label="Views">
          <div role="tablist" aria-label="Views" onKeyDown={onTabKey} className="-mb-px flex gap-1 overflow-x-auto pt-3">
            {TABS.map(([id, label, ids]) => {
              const active = tab === id
              return (
                <button key={id} id={`tab-${id}`} role="tab" aria-selected={active} aria-controls="panel"
                  tabIndex={active ? 0 : -1} ref={(el) => { tabRefs.current[id] = el }} onClick={() => setTab(id)}
                  className={`focus-ring group relative flex shrink-0 items-baseline gap-2 rounded-t-lg px-3.5 pb-3 pt-2 text-[13px] transition-colors ${active
                    ? 'text-ivory'
                    : 'text-muted hover:text-ivory'}`}>
                  <span className={active ? 'font-medium' : ''}>{label}</span>
                  <span className={`font-mono text-[10px] ${active ? 'text-gold' : 'text-faint group-hover:text-muted'}`}>{ids}</span>
                  <span aria-hidden="true"
                    className={`absolute inset-x-2 bottom-0 h-px transition-opacity ${active ? 'bg-gradient-to-r from-transparent via-gold to-transparent opacity-100' : 'opacity-0'}`} />
                </button>
              )
            })}
          </div>
        </nav>
      </header>

      <main id="panel" role="tabpanel" aria-labelledby={`tab-${tab}`} className="mx-auto min-w-0 max-w-[1360px] px-4 py-6 sm:px-6 sm:py-8">
        {offline && (
          <p role="alert" className="mb-5 rounded-xl border border-state-rose/25 bg-state-rose/[0.07] p-3.5 text-sm text-[#ecc3cb]">
            The Python API is not reachable. Start it with <code className="font-mono text-ivory">python -m worstree serve</code>.
          </p>
        )}
        <div key={tab} className="fade-up min-w-0">
          {tab === 'autocomplete' && <AutocompletePanel />}
          {tab === 'explorer' && <TrieExplorer onMutated={refreshInfo} />}
          {tab === 'algorithms' && <AlgorithmsPanel />}
          {tab === 'structure' && <StructurePanel info={info} onChanged={refreshInfo} />}
          {tab === 'benchmarks' && <BenchmarkPanel />}
          {tab === 'scenarios' && <ScenarioTable />}
        </div>
      </main>
    </div>
  )
}
