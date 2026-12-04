import { useCallback, useEffect, useState } from 'react'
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

export default function App() {
  const [tab, setTab] = useState('autocomplete')
  const [info, setInfo] = useState(null)
  const [offline, setOffline] = useState(false)

  const refreshInfo = useCallback(() => {
    api('/info').then(({ data }) => { setInfo(data); setOffline(false) }).catch(() => setOffline(true))
  }, [])
  useEffect(refreshInfo, [refreshInfo])

  return (
    <div className="min-h-screen bg-slate-100 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <header className="border-b border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="mx-auto flex max-w-6xl flex-wrap items-end justify-between gap-3 px-4 py-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Worstree</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">Trie (prefix tree) — every result below is computed by the Python engine</p>
          </div>
          {info && (
            <p className="font-mono text-xs text-slate-600 dark:text-slate-400">
              {info.dictionary} · {fmt.int(info.words)} words · {fmt.int(info.nodes)} nodes
            </p>
          )}
        </div>
        <nav className="mx-auto flex max-w-6xl gap-1 overflow-x-auto px-4">
          {TABS.map(([id, label, ids]) => (
            <button key={id} onClick={() => setTab(id)}
              className={`whitespace-nowrap border-b-2 px-3 py-2 text-sm ${tab === id
                ? 'border-emerald-600 font-semibold text-emerald-700 dark:text-emerald-400'
                : 'border-transparent text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100'}`}>
              {label} <span className="ml-1 font-mono text-[10px] text-slate-400">{ids}</span>
            </button>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6">
        {offline && (
          <p className="mb-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-700 dark:bg-rose-950 dark:text-rose-300">
            The Python API is not reachable. Start it with <code className="font-mono">python -m worstree serve</code>.
          </p>
        )}
        {tab === 'autocomplete' && <AutocompletePanel />}
        {tab === 'explorer' && <TrieExplorer onMutated={refreshInfo} />}
        {tab === 'algorithms' && <AlgorithmsPanel />}
        {tab === 'structure' && <StructurePanel info={info} onChanged={refreshInfo} />}
        {tab === 'benchmarks' && <BenchmarkPanel />}
        {tab === 'scenarios' && <ScenarioTable />}
      </main>
    </div>
  )
}
