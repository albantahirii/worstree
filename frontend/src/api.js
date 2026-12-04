import { useCallback, useState } from 'react'

// Thin HTTP client: every result shown in the UI comes from the Python API.
export async function api(path, { method = 'GET', body } = {}) {
  const started = performance.now()
  const response = await fetch(`/api${path}`, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  const data = await response.json().catch(() => ({ error: `HTTP ${response.status}` }))
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`)
  return { data, roundTripMs: performance.now() - started }
}

export function query(params) {
  const entries = Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== '')
  return new URLSearchParams(entries).toString()
}

export function useApi() {
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const run = useCallback(async (path, options) => {
    setBusy(true)
    setError(null)
    try {
      return await api(path, options)
    } catch (err) {
      setError(err.message)
      return null
    } finally {
      setBusy(false)
    }
  }, [])
  return { run, error, busy }
}

export const fmt = {
  us: (v) => (v == null ? '—' : v >= 1000 ? `${(v / 1000).toFixed(2)} ms` : `${v.toFixed(1)} µs`),
  int: (v) => (v == null ? '—' : v.toLocaleString('en-US')),
  mib: (bytes) => (bytes == null ? '—' : `${(bytes / 1024 ** 2).toFixed(1)} MiB`),
}
