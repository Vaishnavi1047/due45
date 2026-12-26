import { useState } from 'react'
import { day, percent, post, useApi } from '../api.js'
import { Loading } from '../parts.jsx'

export default function Model({ version, changed }) {
  const { data: m, error } = useApi('/model?v=' + version)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  if (!m) return <Loading error={error} />
  if (!m.auc) return <><h1>Prediction</h1><p>No model yet. Add at least 500 finished invoices, then train it.</p></>
  const top = m.importance[0].value

  async function retrain() {
    setBusy(true); setProblem('')
    try { await post('/model/retrain'); changed() } catch (e) { setProblem(e.message) }
    setBusy(false)
  }

  return (
    <>
      <h1>How good is the prediction?</h1>
      <p className="lead">
        Tested on {m.rows.test} invoices from {day(m.test_period[0])} to {day(m.test_period[1])}. The model had not seen them. {percent(m.late_share)} of them were really late.
      </p>
      <table>
        <thead><tr><th>Test</th><th>What it asks</th><th>Dues45 model</th><th>Simple rule: “late before, late again”</th></tr></thead>
        <tbody>
          <tr><td>AUC-ROC</td><td>Pick one late and one on-time bill. How often is the late one ranked riskier? 0.5 is a coin toss.</td><td><b>{m.auc.toFixed(3)}</b></td><td>{m.simple_rule.auc.toFixed(3)}</td></tr>
          <tr><td>PR-AUC</td><td>When we raise an alarm, is it right, and do we catch most late bills? Higher is better.</td><td><b>{m.pr_auc.toFixed(3)}</b></td><td>{m.simple_rule.pr_auc.toFixed(3)}</td></tr>
          <tr><td>Brier score</td><td>How far are the percentages from what happened? Lower is better.</td><td><b>{m.brier.toFixed(3)}</b></td><td>{m.simple_rule.brier.toFixed(3)}</td></tr>
        </tbody>
      </table>
      <p className="muted">This is made-up demo data, so these scores show that the pipeline works. They do not show how it will do on real buyers.</p>

      <div className="two">
        <section>
          <h2>Does 40% really mean 40%?</h2>
          <p className="muted">Test invoices grouped by predicted risk. The two numbers should be close.</p>
          <table>
            <thead><tr><th>We predicted</th><th>Were really late</th><th>Invoices</th></tr></thead>
            <tbody>{m.calibration.map((c) => <tr key={c.predicted}><td>{percent(c.predicted)}</td><td><b>{percent(c.actual)}</b></td><td>{c.count}</td></tr>)}</tbody>
          </table>
        </section>
        <section>
          <h2>What the model looks at most</h2>
          <ul className="reasons plainbars">
            {m.importance.map((f) => <li key={f.feature}><span>{f.feature}</span><i className="down" style={{ width: `${(f.value / top) * 100}%` }} /></li>)}
          </ul>
        </section>
      </div>
      <section>
        <h2>Learn from new payments</h2>
        <p>Last trained on {day(m.trained_on)} with {m.rows.train} invoices. Train again after more bills are paid.</p>
        <button disabled={busy} onClick={retrain}>{busy ? 'Training, about 10 seconds…' : 'Train again'}</button>
        {problem && <p className="error" role="alert">{problem}</p>}
      </section>
    </>
  )
}
