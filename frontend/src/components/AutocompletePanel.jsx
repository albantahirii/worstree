import { useCallback, useEffect, useRef, useState } from 'react'
import { api, fmt, query } from '../api'
import { CHIP, Card, ErrorText, Metric, Select, TextInput, WordList } from './ui'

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
    <Card title="Autocomplete" scenarios={['S06', 'S07', 'S08', 'S13']} className="min-w-0">
      <div className="flex flex-col gap-3 md:flex-row md:items-stretch">
        <div className="relative min-w-0 flex-1">
          <svg aria-hidden="true" viewBox="0 0 20 20" className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-gold/70">
            <circle cx="8.5" cy="8.5" r="5.5" fill="none" stroke="currentColor" strokeWidth="1.5" />
            <path d="m13 13 4 4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
          </svg>
          <TextInput
            size="lg"
            className="pl-11"
            value={prefix}
            onChange={(e) => { setPrefix(e.target.value); setNote('') }}
            onKeyDown={onKeyDown}
            placeholder="Type a prefix… (Tab extends it)"
            aria-label="Prefix"
            autoFocus
          />
        </div>
        <Select value={mode} onChange={setMode} options={MODES} label="Result mode" />
      </div>
      <ErrorText error={error} />
      {note && <p className="mt-3 text-sm text-mint" aria-live="polite">{note}</p>}

      {result && (
        <>
          <div className="my-5 grid grid-cols-2 gap-2.5 lg:grid-cols-[1fr_1fr_1.35fr_1fr]">
            <Metric label="Words with prefix (S08, O(L))" value={fmt.int(result.total ?? words.length)} />
            <Metric label="Returned" value={fmt.int(words.length)} />
            <Metric label="Algorithm time (Python)" value={fmt.us(result.elapsed_us)} emphasis="gold"
                    hint={mode === 'top' ? 'visits the whole subtree' : 'measured with perf_counter_ns'} />
            <Metric label="HTTP round trip" value={roundTrip ? `${roundTrip.toFixed(1)} ms` : '—'} hint="network + JSON + render" emphasis="transport" />
          </div>
          <WordList
            words={words}
            renderWord={(w, i) => (
              <button key={i} onClick={() => select(w)} title="Select: frequency +1 (S07)"
                className={`${CHIP} focus-ring transition-colors hover:border-gold/40 hover:bg-gold/[0.08] hover:text-ivory`}>
                {w}
                {mode === 'top' && <span className="ml-1.5 text-[11px] text-gold">×{result.results[i].frequency}</span>}
              </button>
            )}
          />
        </>
      )}
    </Card>
  )
}
