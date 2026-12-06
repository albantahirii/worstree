// Shared presentation primitives. Visual only: every value they show comes from the Python API.

export function Card({ title, scenarios = [], children, className = '', actions, tone = 'default', eyebrow }) {
  const surface = tone === 'quiet' ? 'glass-quiet' : 'glass'
  return (
    <section className={`${surface} rounded-2xl p-5 sm:p-6 ${className}`}>
      <header className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          {eyebrow && <div className="mb-1 font-mono text-[10px] uppercase tracking-[0.18em] text-faint">{eyebrow}</div>}
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-[15px] font-semibold tracking-tight text-ivory">{title}</h2>
            {scenarios.map((id) => <Tag key={id}>{id}</Tag>)}
          </div>
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </header>
      {children}
    </section>
  )
}

export function Tag({ children, tone = 'gold' }) {
  const tones = {
    gold: 'border-gold/25 bg-gold/[0.07] text-gold',
    emerald: 'border-gold/25 bg-gold/[0.07] text-gold',
    mint: 'border-mint/20 bg-mint/[0.06] text-mint',
    slate: 'border-white/10 bg-white/[0.03] text-muted',
  }
  return (
    <span className={`inline-flex items-center rounded-md border px-1.5 py-[1px] font-mono text-[10.5px] leading-4 tracking-wide ${tones[tone] ?? tones.gold}`}>
      {children}
    </span>
  )
}

// `emphasis="gold"` marks the single value a panel is about; `emphasis="transport"` is
// a deliberately quieter style for client-side measurements (network, rendering).
export function Metric({ label, value, hint, emphasis }) {
  const surface = emphasis === 'gold' ? 'glass-gold' : emphasis === 'transport' ? 'border border-dashed border-white/10 bg-transparent' : 'glass-quiet'
  const valueStyle = emphasis === 'gold'
    ? 'text-gradient-gold text-2xl'
    : emphasis === 'transport' ? 'text-muted text-lg' : 'text-ivory text-lg'
  return (
    <div className={`${surface} min-w-0 rounded-xl px-3.5 py-3`}>
      <div className={`text-[11px] leading-4 ${emphasis === 'gold' ? 'text-gold/80' : 'text-muted'}`}>{label}</div>
      <div className={`mt-1 break-words font-mono font-semibold tabular-nums leading-tight ${valueStyle}`}>{value}</div>
      {hint && <div className="mt-1 text-[11px] leading-4 text-faint">{hint}</div>}
    </div>
  )
}

export function Button({ children, variant = 'primary', className = '', ...props }) {
  const styles = {
    primary: 'bg-gradient-to-b from-[#e3d4ae] to-[#bfa978] text-ink-950 shadow-[inset_0_1px_0_rgb(255_255_255/0.45),0_8px_22px_-12px_rgb(212_194_154/0.7)] hover:from-[#ecdfbd] hover:to-[#c9b384]',
    secondary: 'border border-mint/15 bg-ink-700/40 text-ivory hover:border-mint/30 hover:bg-ink-700/70',
    danger: 'border border-state-rose/35 bg-state-rose/[0.08] text-[#ecc3cb] hover:border-state-rose/60 hover:bg-state-rose/[0.15]',
    ghost: 'text-muted hover:bg-white/[0.04] hover:text-ivory',
  }
  return (
    <button
      className={`focus-ring inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-lg px-3.5 py-2 text-[13px] font-medium transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-45 ${styles[variant]} ${className}`}
      {...props}
    >
      {children}
    </button>
  )
}

export function TextInput({ className = '', size, ...props }) {
  const sizing = size === 'lg' ? 'px-4 py-3.5 text-lg' : 'px-3 py-2 text-sm'
  return (
    <input
      className={`w-full rounded-lg border border-mint/12 bg-ink-950/70 font-mono text-ivory shadow-[inset_0_1px_3px_rgb(0_0_0/0.5)] outline-none transition-colors placeholder:text-faint focus:border-gold/50 focus:ring-2 focus:ring-gold/15 ${sizing} ${className}`}
      autoComplete="off"
      spellCheck="false"
      {...props}
    />
  )
}

export function Select({ value, onChange, options, label }) {
  return (
    <div className="relative shrink-0">
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        aria-label={label}
        className="focus-ring h-full w-full cursor-pointer appearance-none rounded-lg border border-mint/12 bg-ink-800/80 py-2 pl-3 pr-8 text-sm text-ivory outline-none transition-colors hover:border-mint/25 focus:border-gold/50"
      >
        {options.map(([v, text]) => <option key={v} value={v} className="bg-ink-900">{text}</option>)}
      </select>
      <svg aria-hidden="true" viewBox="0 0 12 12" className="pointer-events-none absolute right-2.5 top-1/2 h-3 w-3 -translate-y-1/2 text-muted">
        <path d="M2.5 4.5 6 8l3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </div>
  )
}

export function ErrorText({ error }) {
  return error ? (
    <p role="alert" className="mt-3 rounded-lg border border-state-rose/25 bg-state-rose/[0.07] px-3 py-2 text-sm text-[#ecc3cb]">{error}</p>
  ) : null
}

export function WordList({ words, limit = 400, renderWord }) {
  if (!words?.length) return <p className="text-sm text-muted">No results.</p>
  const shown = words.slice(0, limit)
  return (
    <div>
      <div className="flex max-h-80 flex-wrap content-start gap-1.5 overflow-y-auto pr-1">
        {shown.map((w, i) => (renderWord ? renderWord(w, i) : (
          <span key={i} className={CHIP}>{w}</span>
        )))}
      </div>
      {words.length > limit && (
        <p className="mt-3 text-xs text-faint">
          Browser renders the first {limit} of {words.length.toLocaleString('en-US')} results; the API returned all of them.
        </p>
      )}
    </div>
  )
}

export const CHIP = 'rounded-md border border-mint/10 bg-ink-800/60 px-2 py-[3px] font-mono text-[13px] text-ivory/90'

// Table styling shared by the analytics views.
export function DataTable({ head, rows, align = [], dense = false }) {
  return (
    <div className="glass-quiet overflow-x-auto rounded-xl">
      <table className="w-full border-collapse text-left text-[13px]">
        <thead>
          <tr className="border-b hairline">
            {head.map((h, j) => (
              <th key={h} scope="col"
                className={`whitespace-nowrap px-3 py-2.5 text-[11px] font-medium text-muted ${align[j] === 'right' ? 'text-right' : ''}`}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody className="font-mono tabular-nums text-ivory/85">
          {rows.map((row, i) => (
            <tr key={i} className="border-t border-white/[0.035] transition-colors hover:bg-mint/[0.03]">
              {row.map((cell, j) => (
                <td key={j} className={`whitespace-nowrap px-3 ${dense ? 'py-1.5' : 'py-2'} ${align[j] === 'right' ? 'text-right' : ''}`}>{cell}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function SectionLabel({ children }) {
  return <h3 className="mb-3 text-[12px] font-medium text-muted">{children}</h3>
}
