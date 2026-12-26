// Small pieces used on several pages.
import { percent, STEP_NAMES } from './api.js'

export function Loading({ error }) {
  return <p className={error ? 'error' : 'muted'} role={error ? 'alert' : 'status'}>{error ?? 'Loading…'}</p>
}

const BAND_WORD = { low: 'Low', medium: 'Medium', high: 'High', unknown: 'Not scored' }
export function Risk({ risk, band }) {
  return (
    <span className={'risk ' + band}>
      {risk == null ? BAND_WORD.unknown : <><b>{percent(risk)}</b> {BAND_WORD[band]}</>}
    </span>
  )
}

// The legal clock: where is this bill between "goods accepted" and "deadline"?
// Every clock in a list uses the same 0-90 day scale, so rows can be compared.
export function Clock({ age, allowed, steps, scale = 90 }) {
  const at = (d) => `${(Math.min(Math.max(d, 0), scale) / scale) * 100}%`
  const words = age > allowed ? `Day ${age}, ${age - allowed} past the limit` : `Day ${age} of ${allowed}`
  return (
    <div className={'clock' + (steps ? ' big' : '')}>
      <div className="track" role="img" aria-label={words}>
        <i className="allowed" style={{ width: at(allowed) }} />
        <i className="used" style={{ width: at(Math.min(age, allowed)) }} />
        {age > allowed && <i className="over" style={{ left: at(allowed), width: `calc(${at(age)} - ${at(allowed)})` }} />}
        <i className="limit" style={{ left: at(allowed) }} />
        {steps?.map((s) => <i key={s.step} className="stop" style={{ left: at(s.day) }} title={STEP_NAMES[s.step]} />)}
      </div>
      <small>{words}</small>
    </div>
  )
}

export function Tabs({ value, onChange, options, label }) {
  return (
    <div className="tabs" role="group" aria-label={label}>
      {options.map(([key, text]) => (
        <button key={key} aria-pressed={value === key} onClick={() => onChange(key)}>{text}</button>
      ))}
    </div>
  )
}
