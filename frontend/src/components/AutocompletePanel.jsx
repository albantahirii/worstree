import { useCallback, useEffect, useRef, useState } from 'react'
import { api, fmt, query } from '../api'
import { Card, ErrorText, Metric, Select, TextInput, WordList } from './ui'

const MODES = [
  ['all', 'All completions (S06)'],
  ['limit', 'First 20 (S06 with limit)'],
  ['top', 'Top 10 by frequency (S07)'],
]

export default function AutocompletePanel() {
  const [prefix, setPrefix] = useState('algo')
  const [mode, setMode] = useState('all')
  const [result, setResult] = useState(null)
  const [roundTrip, setRoundTrip] = useState(null)
  const [note, setNote] = useState('')
  const [error, setError] = useState(null)
  const latest = useRef(0)

  const load = useCallback(async (currentPrefix, currentMode) => {
    const id = ++latest.current
    const path = currentMode === 'top'
      ? `/top?${query({ prefix: currentPrefix, k: 10 })}`
      : `/complete?${query({ prefix: currentPrefix, limit: currentMode === 'limit' ? 20 : undefined })}`
    try {
      const { data, roundTripMs } = await api(path)
      if (id !== latest.current) return // a newer keystroke already answered
      setResult(data)
      setRoundTrip(roundTripMs)
      setError(null)
    } catch (err) {
      if (id === latest.current) setError(err.message)
    }
  }, [])

  useEffect(() => {
    const timer = setTimeout(() => load(prefix, mode), 60)
    return () => clearTimeout(timer)
  }, [prefix, mode, load])

  async function onKeyDown(event) {
    if (event.key !== 'Tab') return
    event.preventDefault()
    try {
      const { data } = await api(`/extend?${query({ prefix })}`)
      if (data.extension && data.extension !== prefix) {
        setNote(`Tab extended “${prefix}” → “${data.extension}” (S13)`)
        setPrefix(data.extension)
      } else {
        setNote(data.extension ? 'Tab: the path branches here, nothing to extend (S13)' : 'Tab: no word has this prefix')
      }
    } catch (err) {
      setError(err.message)
    }
  }

  async function select(word) {
    try {
      const { data } = await api(`/words/${encodeURIComponent(word)}/select`, { method: 'POST' })
      setNote(`Selected “${word}” → frequency ${data.frequency}, persisted in SQLite (S07)`)
      load(prefix, mode)
    } catch (err) {
      setError(err.message)
    }
  }

  const words = mode === 'top' ? (result?.results ?? []).map((r) => r.word) : result?.results ?? []

  return (
    <Card title="Autocomplete" scenarios={['S06', 'S07', 'S08', 'S13']}>
      <div className="flex flex-col gap-3 sm:flex-row">
        <TextInput
          value={prefix}
          onChange={(e) => { setPrefix(e.target.value); setNote('') }}
          onKeyDown={onKeyDown}
          placeholder="Type a prefix… (Tab extends it)"
          autoFocus
        />
        <Select value={mode} onChange={setMode} options={MODES} />
      </div>
      <ErrorText error={error} />
      {note && <p className="mt-2 text-sm text-emerald-700 dark:text-emerald-400">{note}</p>}

      {result && (
        <>
          <div className="my-4 grid grid-cols-2 gap-2 md:grid-cols-4">
            <Metric label="Words with prefix (S08, O(L))" value={fmt.int(result.total ?? words.length)} />
            <Metric label="Returned" value={fmt.int(words.length)} />
            <Metric label="Algorithm time (Python)" value={fmt.us(result.elapsed_us)}
                    hint={mode === 'top' ? 'visits the whole subtree' : 'measured with perf_counter_ns'} />
            <Metric label="HTTP round trip" value={roundTrip ? `${roundTrip.toFixed(1)} ms` : '—'} hint="network + JSON + render" />
          </div>
          <WordList
            words={words}
            renderWord={(w, i) => (
              <button key={i} onClick={() => select(w)} title="Select: frequency +1 (S07)"
                className="rounded bg-slate-100 px-2 py-0.5 font-mono text-sm hover:bg-emerald-100 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-emerald-900">
                {w}
                {mode === 'top' && <span className="ml-1 text-xs text-emerald-600">×{result.results[i].frequency}</span>}
              </button>
            )}
          />
        </>
      )}
    </Card>
  )
}
