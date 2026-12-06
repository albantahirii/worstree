import { useEffect, useState } from 'react'
import { useApi } from '../api'
import { Card, ErrorText, Tag } from './ui'

// Notation of the complexity columns, as defined in docs/spec/SPEC.md §0 and used by worstree/scenarios.py.
const NOTATION = [
  ['L', 'key length'],
  ['N', 'words'],
  ['V', 'total nodes'],
  ['S', 'subtree nodes'],
  ['S_v', 'visited nodes'],
  ['M', 'matches'],
  ['M_a', 'words in the I3 list of a cached ancestor'],
  ['T', 'I3 cache threshold (500 words)'],
  ['k', 'limit'],
  ['H', 'height'],
  ['P', 'pattern length'],
  ['σ', 'alphabet size'],
  ['E', 'extension length'],
  ['n', 'text length'],
]

const HEAD = ['ID', 'Scenario', 'Structure', 'Algorithm', 'Time', 'Space', 'Module', 'Endpoint']

// The catalogue is served by the backend (worstree/scenarios.py), the same source the docs use.
export default function ScenarioTable() {
  const { run, error } = useApi()
  const [scenarios, setScenarios] = useState([])
  useEffect(() => { run('/scenarios').then((res) => res && setScenarios(res.data)) }, [run])

  return (
    <Card title="Scenario catalogue — data structures, algorithms and complexity" className="min-w-0">
      <ErrorText error={error} />
      <dl className="mb-4 flex flex-wrap gap-x-4 gap-y-1.5 text-[11.5px]">
        {NOTATION.map(([symbol, meaning]) => (
          <div key={symbol} className="flex items-baseline gap-1.5">
            <dt className="font-mono text-gold">{symbol}</dt>
            <dd className="text-muted">= {meaning}</dd>
          </div>
        ))}
      </dl>
      <div className="glass-quiet max-h-[70vh] overflow-auto rounded-xl">
        <table className="w-full min-w-[1080px] border-collapse text-left text-[12.5px]">
          <thead className="sticky top-0 z-10 bg-ink-900/95 backdrop-blur">
            <tr className="border-b hairline">
              {HEAD.map((h) => <th key={h} scope="col" className="whitespace-nowrap px-3 py-2.5 text-[11px] font-medium text-muted">{h}</th>)}
            </tr>
          </thead>
          <tbody className="text-ivory/85">
            {scenarios.map((s) => (
              <tr key={s.id} className="border-t border-white/[0.035] align-top transition-colors hover:bg-mint/[0.03]">
                <td className="px-3 py-2.5"><Tag>{s.id}</Tag></td>
                <td className="px-3 py-2.5 font-medium text-ivory">{s.title}</td>
                <td className="px-3 py-2.5">{s.structure}</td>
                <td className="px-3 py-2.5 text-ivory/75">{s.algorithm}</td>
                <td className="px-3 py-2.5 font-mono text-[11.5px] text-mint">{s.time}</td>
                <td className="px-3 py-2.5 font-mono text-[11.5px] text-ivory/75">{s.space}</td>
                <td className="whitespace-nowrap px-3 py-2.5 font-mono text-[11.5px] text-muted">{s.module}</td>
                <td className="whitespace-nowrap px-3 py-2.5 font-mono text-[11.5px] text-gold/85">{s.endpoint}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  )
}
