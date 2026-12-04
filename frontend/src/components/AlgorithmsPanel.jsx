import { useState } from 'react'
import { fmt, query, useApi } from '../api'
import { Button, Card, ErrorText, Metric, Select, TextInput, WordList } from './ui'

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
    <Card title={title} scenarios={[scenario]}>
      <form onSubmit={submit} className="flex gap-2">
        <TextInput value={value} onChange={(e) => setValue(e.target.value)} placeholder={placeholder} />
        {extra}
        <Button type="submit" disabled={busy}>Run</Button>
      </form>
      <ErrorText error={error} />
      {data && <div className="mt-4">{render(data)}</div>}
    </Card>
  )
}

export default function AlgorithmsPanel() {
  const [distance, setDistance] = useState('2')
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <QueryCard
        title="Spelling suggestions — Levenshtein DP with pruning" scenario="S09" initial="algoritm" placeholder="misspelled word"
        extra={<Select value={distance} onChange={setDistance} options={[0, 1, 2, 3].map((d) => [String(d), `d ≤ ${d}`])} />}
        buildPath={(word) => `/fuzzy?${query({ word, distance })}`}
        render={(d) => (
          <>
            <div className="mb-3 grid grid-cols-3 gap-2">
              <Metric label="Visited nodes" value={fmt.int(d.visited_nodes)} />
              <Metric label="Pruned" value={`${(100 - (100 * d.visited_nodes) / d.total_nodes).toFixed(1)}%`} hint={`of ${fmt.int(d.total_nodes)} nodes`} />
              <Metric label="Time" value={fmt.us(d.elapsed_us)} />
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
            <div className="mb-3 grid grid-cols-2 gap-2">
              <Metric label="Matches" value={fmt.int(d.total)} />
              <Metric label="Time" value={fmt.us(d.elapsed_us)} />
            </div>
            <WordList words={d.results} />
          </>
        )}
      />
      <QueryCard
        title="Longest prefix match" scenario="S11" initial="algorithmically" placeholder="text"
        buildPath={(text) => `/longest-prefix?${query({ text })}`}
        render={(d) => (
          <p className="font-mono text-lg dark:text-slate-100">
            {d.match ? <><span className="rounded bg-emerald-200 px-1 dark:bg-emerald-800">{d.match}</span>{d.text.slice(d.match.length)}</> : 'no stored word is a prefix of this text'}
            <span className="ml-3 text-sm text-slate-500">{fmt.us(d.elapsed_us)}</span>
          </p>
        )}
      />
      <QueryCard
        title="Word segmentation — dynamic programming" scenario="S12" initial="thequickbrownfox" placeholder="text without spaces"
        buildPath={(text) => `/segment?${query({ text })}`}
        render={(d) => (
          <p className="font-mono text-lg dark:text-slate-100">
            {d.words ? d.words.join(' · ') : 'no segmentation exists'}
            <span className="ml-3 text-sm text-slate-500">{d.words ? `${d.words.length} words, ` : ''}{fmt.us(d.elapsed_us)}</span>
          </p>
        )}
      />
    </div>
  )
}
