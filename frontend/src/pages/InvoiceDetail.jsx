import { useState } from 'react'
import { channelName, day, percent, post, rupees, STEP_NAMES, useApi } from '../api.js'
import { Clock, Loading, Risk } from '../parts.jsx'

export default function InvoiceDetail({ id, version, changed }) {
  const { data: i, error, reload } = useApi(`/invoices/${id}?v=${version}`)
  const [problem, setProblem] = useState('')
  if (!i) return <Loading error={error} />
  const c = i.cost
  const steps = i.plan.map((s) => ({ ...s, day: Math.round((new Date(s.on) - new Date(i.accepted_on)) / 864e5) }))
  const strongest = Math.max(...i.reasons.map((r) => Math.abs(r.push)), 0.01)
  const dispute = () => post(`/invoices/${id}/dispute`).then(() => { reload(); changed() }, (e) => setProblem(e.message))

  return (
    <>
      <p><a href="#/invoices">All invoices</a></p>
      <h1>{i.buyer} owes {rupees(i.balance)}</h1>
      <p className="lead">{i.number}, accepted {day(i.accepted_on)}, {i.written_agreement ? 'written agreement' : 'no written agreement'}, due {day(i.deadline)}
        {i.paid_on && <>. <b>Paid on {day(i.paid_on)}.</b></>}</p>
      {!i.paid_on && <Clock age={i.age} allowed={i.allowed_days} steps={steps} scale={Math.max(60, i.age + 5)} />}

      <div className="two">
        <section>
          <h2>Will it be late?</h2>
          <p><Risk risk={i.risk} band={i.band} /> chance of missing the deadline, judged on the invoice date.</p>
          <ul className="reasons">
            {i.reasons.map((r) => (
              <li key={r.text}>
                <span>{r.text}</span>
                <i className={r.push > 0 ? 'up' : 'down'} style={{ width: `${(Math.abs(r.push) / strongest) * 100}%` }} />
                <small>{r.push > 0 ? 'raises risk' : 'lowers risk'}</small>
              </li>
            ))}
          </ul>
        </section>

        <section>
          <h2>What late payment costs the buyer</h2>
          {!i.covered ? <p>The MSME payment law does not cover this supplier, so no legal costs are shown or sent. See Settings.</p> : (
            <dl className="facts">
              {c.interest_so_far > 0 && !i.paid_on && <div><dt>Interest so far</dt><dd>{rupees(c.interest_so_far)}</dd></div>}
              <div><dt>Interest if one month late, at {c.interest_rate}%</dt><dd>{rupees(c.interest_if_30_days_late)}</dd></div>
              <div><dt>Deduction that moves to a later year if unpaid after {day(c.deduction_safe_until)}</dt><dd>{rupees(c.deduction_at_stake)}</dd></div>
              <div><dt>Tax that falls due earlier because of it, at 25%</dt><dd>{rupees(c.tax_brought_forward)}</dd></div>
              {c.msme1_applies && !i.paid_on && <div><dt>Buyer must list this in form MSME-1</dt><dd>Yes</dd></div>}
            </dl>
          )}
          <p className="buttons">
            {!i.paid_on && <a className="button" href={'#/pay/' + i.pay_token}>Open buyer's pay page</a>}
            {i.status === 'late' && i.covered && <a className="button plain" href={`/api/invoices/${id}/recourse.pdf`} target="_blank" rel="noreferrer">Open claim draft (PDF)</a>}
            {!i.paid_on && <button className="quiet" onClick={dispute}>{i.disputed ? 'Dispute is resolved' : 'Mark as disputed'}</button>}
          </p>
          {i.disputed && <p>Follow-ups are paused while this bill is disputed.</p>}
          {problem && <p className="error">{problem}</p>}
        </section>
      </div>

      <section>
        <h2>Follow-up plan</h2>
        <p className="muted">Timing depends on the risk. Tax-cost and recourse messages always wait for your approval.</p>
        <ol className="plan">
          {steps.map((s) => {
            const done = i.actions.find((a) => a.step === s.step)
            return (
              <li key={s.step} className={done ? 'done' : ''}>
                <b>{STEP_NAMES[s.step]}</b>
                <span>Day {s.day}, {day(s.on)}</span>
                <span>{channelName(s.channel)}</span>
                <span>{done ? done.status === 'waiting' ? <a href="#/followups">Waiting for you</a> : done.status : i.paid_on ? 'Not needed' : s.day < i.age ? 'Skipped' : 'Planned'}</span>
                {done && <details><summary>Read message</summary><pre>{done.message}</pre></details>}
              </li>
            )
          })}
        </ol>
      </section>
    </>
  )
}
