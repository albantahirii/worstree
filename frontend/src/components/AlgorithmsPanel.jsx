import { useState } from 'react'
import { fmt, query, useApi } from '../api'
import { Button, CHIP, Card, ErrorText, Metric, Select, TextInput, WordList } from './ui'

// One input → one API call → rendered result. Shared by the four algorithm demos.
function QueryCard({ title, scenario, initial, placeholder, extra, buildPath, render }) {
  const { run, error, busy } = useApi()
  const [value, setValue] = useState(initial)
  const [data, setData] = useState(null)
  async function submit(event) {
    event.preventDefault()
    const res = await run(buildPath(value))
    if (res) setData(res.data)
  }
  return (
    <Card title={title} scenarios={[scenario]} className="flex min-w-0 flex-col">
      <form onSubmit={submit} className="flex min-w-0 flex-wrap gap-2 sm:flex-nowrap">
        <div className="min-w-0 flex-1 basis-48">
          <TextInput value={value} onChange={(e) => setValue(e.target.value)} placeholder={placeholder} aria-label={placeholder} />
        </div>
        {extra}
        <Button type="submit" disabled={busy}>Run</Button>
      </form>
      <ErrorText error={error} />
      {data && <div className="fade-up mt-5">{render(data)}</div>}
    </Card>
  )
}

export default function AlgorithmsPanel() {
  const [distance, setDistance] = useState('2')
  return (
    <div className="grid min-w-0 gap-5 lg:grid-cols-2">
      <QueryCard
        title="Spelling suggestions — Levenshtein DP with pruning" scenario="S09" initial="algoritm" placeholder="misspelled word"
        extra={<Select value={distance} onChange={setDistance} label="Maximum edit distance" options={[0, 1, 2, 3].map((d) => [String(d), `d ≤ ${d}`])} />}
        buildPath={(word) => `/fuzzy?${query({ word, distance })}`}
        render={(d) => (
          <>
            <div className="mb-4 grid grid-cols-3 gap-2">
              <Metric label="Visited nodes" value={fmt.int(d.visited_nodes)} />
              <Metric label="Pruned" value={`${(100 - (100 * d.visited_nodes) / d.total_nodes).toFixed(1)}%`} hint={`of ${fmt.int(d.total_nodes)} nodes`} />
              <Metric label="Time" value={fmt.us(d.elapsed_us)} emphasis="gold" />
            </div>
            <WordList words={d.results.map((r) => `${r.word} (${r.distance})`)} />
          </>
        )}
      />
      <QueryCard
        title="Wildcard search — ? and * with memoization" scenario="S10" initial="al?o*m" placeholder="pattern, e.g. c?t or *tion"
        buildPath={(pattern) => `/pattern?${query({ pattern, limit: 300 })}`}
        render={(d) => (
          <>
            <div className="mb-4 grid grid-cols-2 gap-2">
              <Metric label="Matches" value={fmt.int(d.total)} />
              <Metric label="Time" value={fmt.us(d.elapsed_us)} emphasis="gold" />
            </div>
            <WordList words={d.results} />
          </>
        )}
      />
      <QueryCard
        title="Longest prefix match" scenario="S11" initial="algorithmically" placeholder="text"
        buildPath={(text) => `/longest-prefix?${query({ text })}`}
        render={(d) => (
          <div className="flex flex-wrap items-baseline justify-between gap-3 rounded-xl border border-white/[0.06] bg-ink-950/40 px-4 py-4">
            <p className="min-w-0 break-all font-mono text-xl text-ivory/60">
              {d.match ? <><span className="rounded-md border-b-2 border-gold bg-gold/[0.12] px-1 text-ivory">{d.match}</span>{d.text.slice(d.match.length)}</> : <span className="text-base text-muted">no stored word is a prefix of this text</span>}
            </p>
            <span className="font-mono text-sm text-gold">{fmt.us(d.elapsed_us)}</span>
          </div>
        )}
      />
      <QueryCard
        title="Word segmentation — dynamic programming" scenario="S12" initial="thequickbrownfox" placeholder="text without spaces"
        buildPath={(text) => `/segment?${query({ text })}`}
        render={(d) => (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/[0.06] bg-ink-950/40 px-4 py-4">
            {d.words ? (
              <p className="flex min-w-0 flex-wrap items-center gap-1.5 font-mono text-lg" aria-label={d.words.join(' · ')}>
                {d.words.map((w, i) => (
                  <span key={i} className="flex items-center gap-1.5">
                    {i > 0 && <span className="text-gold/60" aria-hidden="true">·</span>}
                    <span className={`${CHIP} text-base`}>{w}</span>
                  </span>
                ))}
              </p>
            ) : <p className="text-base text-muted">no segmentation exists</p>}
            <span className="font-mono text-sm text-muted">{d.words ? `${d.words.length} words, ` : ''}<span className="text-gold">{fmt.us(d.elapsed_us)}</span></span>
          </div>
        )}
      />
    </div>
  )
}
