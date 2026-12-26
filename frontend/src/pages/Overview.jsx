import { useState } from 'react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { lakh, percent, useApi } from '../api.js'
import { Loading, Tabs } from '../parts.jsx'

export default function Overview({ dashboard: d, version }) {
  if (!d) return <Loading />
  return (
    <>
      <h1>{lakh(d.overdue)} is past its legal deadline</h1>
      <p className="lead">Out of {lakh(d.outstanding)} that buyers owe {d.supplier}.</p>

      <dl className="figures">
        <div><dt>Days of sales waiting (DSO)</dt><dd>{Math.round(d.dso)}</dd></div>
        <div><dt>Paid by the deadline, last 90 days</dt><dd>{percent(d.paid_in_window)}</dd></div>
        <div><dt>High-risk bills still in time</dt><dd>{d.at_risk} <small>of {d.in_time}</small></dd></div>
        <div><dt>Messages waiting for you</dt><dd><a href="#/followups">{d.waiting}</a></dd></div>
      </dl>

      <div className="two">
        <Replay version={version} />
        <section>
          <h2>Buyers to watch</h2>
          <p className="muted">Chance of paying late, on bills that are still in time.</p>
          <ul className="watch">
            {d.watch.map((b) => (
              <li key={b.name}>
                <a href={'#/invoices/' + encodeURIComponent(b.name)}>{b.name}</a>
                <b>{percent(b.risk)}</b>
                <meter min="0" max="1" value={b.risk}>{percent(b.risk)}</meter>
                <small>{lakh(b.money)} in {b.bills} {b.bills === 1 ? 'bill' : 'bills'}</small>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </>
  )
}

function Replay({ version }) {
  const [level, setLevel] = useState('expected')
  const { data: r, error } = useApi(`/replay?level=${level}&v=${version}`)
  if (!r) return <section><Loading error={error} /></section>
  const last = r.line.at(-1)
  return (
    <section>
      <h2>What if Dues45 had run for the last 12 weeks?</h2>
      <Tabs label="Buyer response" value={level} onChange={setLevel}
        options={[['cautious', 'Few respond'], ['expected', 'Some respond'], ['optimistic', 'Many respond']]} />
      <p>
        DSO ends at <b>{last.with.toFixed(0)} days instead of {last.without.toFixed(0)}</b>. That releases {lakh(r.cash)} of
        cash and saves {lakh(r.interest_saved)} of loan interest a year. Paid in time: {percent(r.window_without)} becomes {percent(r.window_with)}.
      </p>
      <div className="legend"><span className="l-with">With Dues45</span><span className="l-without">Without (actual)</span></div>
      <ResponsiveContainer width="100%" height={230}>
        <LineChart data={r.line} margin={{ top: 8, right: 34, left: -14, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke="#d5e6e6" />
          <XAxis dataKey="week" tickFormatter={(w) => 'Wk ' + w} ticks={[0, 4, 8, 12]} tickLine={false} />
          <YAxis domain={[0, 'auto']} tickLine={false} axisLine={false} />
          <Tooltip labelFormatter={(w) => 'Week ' + w} formatter={(v, name) => [v + ' days', name]} />
          <Line name="Without" dataKey="without" stroke="#7b8c8c" strokeWidth={2} dot={false} isAnimationActive={false} />
          <Line name="With Dues45" dataKey="with" stroke="#2c7a7b" strokeWidth={3} dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
      <p className="muted">
        This is a simulation. We assumed that {percent(r.assumptions.nudge)} of buyers pay within 5 days of a nudge
        and {percent(r.assumptions.tax_note)} after a tax-cost note. A pilot must measure the real numbers.
      </p>
    </section>
  )
}
