export function Card({ title, scenarios = [], children, className = '' }) {
  return (
    <section className={`rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 ${className}`}>
      <header className="mb-4 flex flex-wrap items-center gap-2">
        <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">{title}</h2>
        {scenarios.map((id) => <Tag key={id}>{id}</Tag>)}
      </header>
      {children}
    </section>
  )
}

export function Tag({ children, tone = 'emerald' }) {
  const tones = {
    emerald: 'bg-emerald-50 text-emerald-700 ring-emerald-200 dark:bg-emerald-950 dark:text-emerald-300 dark:ring-emerald-800',
    slate: 'bg-slate-100 text-slate-700 ring-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:ring-slate-700',
  }
  return <span className={`rounded-md px-1.5 py-0.5 font-mono text-xs ring-1 ${tones[tone]}`}>{children}</span>
}

export function Metric({ label, value, hint }) {
  return (
    <div className="rounded-lg bg-slate-50 px-3 py-2 dark:bg-slate-800/60">
      <div className="text-xs text-slate-500 dark:text-slate-400">{label}</div>
      <div className="font-mono text-lg font-semibold text-slate-900 tabular-nums dark:text-slate-100">{value}</div>
      {hint && <div className="text-xs text-slate-500 dark:text-slate-400">{hint}</div>}
    </div>
  )
}

export function Button({ children, variant = 'primary', ...props }) {
  const styles = {
    primary: 'bg-emerald-600 text-white hover:bg-emerald-700',
    secondary: 'bg-slate-100 text-slate-800 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-100 dark:hover:bg-slate-700',
    danger: 'bg-rose-600 text-white hover:bg-rose-700',
  }
  return (
    <button
      className={`rounded-lg px-3 py-2 text-sm font-medium transition disabled:opacity-50 ${styles[variant]}`}
      {...props}
    >
      {children}
    </button>
  )
}

export function TextInput(props) {
  return (
    <input
      className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 font-mono text-sm text-slate-900 outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-200 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100 dark:focus:ring-emerald-900"
      autoComplete="off"
      spellCheck="false"
      {...props}
    />
  )
}

export function Select({ value, onChange, options }) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="rounded-lg border border-slate-300 bg-white px-2 py-2 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
    >
      {options.map(([v, label]) => <option key={v} value={v}>{label}</option>)}
    </select>
  )
}

export function ErrorText({ error }) {
  return error ? <p className="mt-2 text-sm text-rose-600 dark:text-rose-400">{error}</p> : null
}

export function WordList({ words, limit = 400, renderWord }) {
  if (!words?.length) return <p className="text-sm text-slate-500">No results.</p>
  const shown = words.slice(0, limit)
  return (
    <div>
      <div className="flex max-h-72 flex-wrap gap-1.5 overflow-y-auto">
        {shown.map((w, i) => (renderWord ? renderWord(w, i) : (
          <span key={i} className="rounded bg-slate-100 px-2 py-0.5 font-mono text-sm dark:bg-slate-800 dark:text-slate-200">{w}</span>
        )))}
      </div>
      {words.length > limit && (
        <p className="mt-2 text-xs text-slate-500">
          Browser renders the first {limit} of {words.length.toLocaleString('en-US')} results; the API returned all of them.
        </p>
      )}
    </div>
  )
}
