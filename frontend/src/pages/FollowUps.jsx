import { useState } from 'react'
import { channelName, day, post, rupees, STEP_NAMES, useApi } from '../api.js'
import { Loading, Tabs } from '../parts.jsx'

export default function FollowUps({ version, changed }) {
  const [status, setStatus] = useState('waiting')
  const [busy, setBusy] = useState(0)
  const [problem, setProblem] = useState('')
  const { data, error } = useApi(`/actions?status=${status}&v=${version}`)

  async function decide(a, choice) {
    setBusy(a.id)
    setProblem('')
    try { await post(`/actions/${a.id}/${choice}`) } catch (e) { setProblem(e.message) }
    setBusy(0)
    changed()
  }

  return (
    <>
      <h1>Follow-ups</h1>
      <p className="lead">Friendly messages go out by themselves. Anything that mentions tax, interest or a claim waits here for you.</p>
      <Tabs label="Show" value={status} onChange={setStatus}
        options={[['waiting', 'Need approval'], ['sent', 'Sent'], ['failed', 'Failed'], ['rejected', 'Rejected'], ['cancelled', 'Cancelled']]} />
      {problem && <p className="error" role="alert">{problem}</p>}
      {!data ? <Loading error={error} /> : data.length === 0 ? <p>Nothing here. New drafts appear when a bill gets close to its deadline.</p> : (
        <ul className="letters">
          {data.map((a) => (
            <li key={a.id}>
              <header>
                <span><b>{STEP_NAMES[a.step]}</b> to <a href={'#/invoice/' + a.invoice_id}>{a.buyer}</a></span>
                <b className="money">{rupees(a.amount)}</b>
              </header>
              <pre>{a.message}</pre>
              <footer>
                {a.status === 'waiting' || a.status === 'failed' ? (
                  <>
                    <button disabled={busy === a.id} onClick={() => decide(a, 'approve')}>Approve and send by {channelName(a.channel)}</button>
                    <button className="quiet" disabled={busy === a.id} onClick={() => decide(a, 'reject')}>Reject</button>
                  </>
                ) : null}
                <small>{day(a.on)}{a.note && '. ' + a.note}</small>
              </footer>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
