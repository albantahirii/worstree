import { useEffect, useState } from 'react'
import { useApi } from '../api'
import { Card, ErrorText, Tag } from './ui'

// The catalogue is served by the backend (worstree/scenarios.py), the same source the docs use.
export default function ScenarioTable() {
  const { run, error } = useApi()
  const [scenarios, setScenarios] = useState([])
  useEffect(() => { run('/scenarios').then((res) => res && setScenarios(res.data)) }, [run])

  return (
    <Card title="Scenario catalogue — data structures, algorithms and complexity">
      <ErrorText error={error} />
      <p className="mb-3 text-xs text-slate-500">
        L = key length · N = words · S = subtree nodes · M = matches · k = limit · H = height · P = pattern length ·
        T = all nodes · σ = alphabet size · E = extension length · n = text length
      </p>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="text-xs text-slate-500">
            <tr>{['ID', 'Scenario', 'Structure', 'Algorithm', 'Time', 'Space', 'Module', 'Endpoint'].map((h) => <th key={h} className="py-1 pr-3">{h}</th>)}</tr>
          </thead>
          <tbody className="dark:text-slate-300">
            {scenarios.map((s) => (
              <tr key={s.id} className="border-t border-slate-100 align-top dark:border-slate-800">
                <td className="py-1.5 pr-3"><Tag>{s.id}</Tag></td>
                <td className="pr-3 font-medium">{s.title}</td>
                <td className="pr-3">{s.structure}</td>
                <td className="pr-3">{s.algorithm}</td>
                <td className="pr-3 font-mono text-xs">{s.time}</td>
                <td className="pr-3 font-mono text-xs">{s.space}</td>
                <td className="pr-3 font-mono text-xs">{s.module}</td>
                <td className="font-mono text-xs">{s.endpoint}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  )
}
