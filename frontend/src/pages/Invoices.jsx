import { useState } from 'react'
import { rupees, useApi } from '../api.js'
import { Clock, Loading, Risk, Tabs } from '../parts.jsx'

export default function Invoices({ id: buyer, version }) {
  const [status, setStatus] = useState('open')
  const [search, setSearch] = useState(decodeURIComponent(buyer ?? ''))
  const [limit, setLimit] = useState(25)
  const { data, error } = useApi(`/invoices?status=${status}&limit=${limit}&search=${encodeURIComponent(search)}&v=${version}`)
  return (
    <>
      <h1>Invoices</h1>
      <div className="bar">
        <Tabs label="Show" value={status} onChange={setStatus}
          options={[['open', 'In time'], ['late', 'Past deadline'], ['disputed', 'Disputed'], ['paid', 'Paid']]} />
        <input type="search" aria-label="Search buyer or invoice number" placeholder="Buyer or invoice number"
          value={search} onChange={(e) => setSearch(e.target.value)} />
      </div>
      {!data ? <Loading error={error} /> : data.total === 0 ? <p>No invoices here. Try another tab or clear the search.</p> : (
        <>
          <ul className="rows">
            {data.rows.map((i) => (
              <li key={i.id}>
                <a href={'#/invoice/' + i.id}>
                  <span><b>{i.buyer}</b><small>{i.number}</small></span>
                  <span className="money">{rupees(i.amount)}</span>
                  {i.status === 'paid' ? <span className="muted">Paid on day {Math.round((new Date(i.paid_on) - new Date(i.accepted_on)) / 864e5)} of {i.allowed_days} allowed</span>
                    : <Clock age={i.age} allowed={i.allowed_days} />}
                  <Risk risk={i.risk} band={i.band} />
                </a>
              </li>
            ))}
          </ul>
          <p className="muted">
            Showing {data.rows.length} of {data.total}. {data.rows.length < data.total && limit < 500 && <button className="quiet" onClick={() => setLimit(Math.min(500, limit * 2))}>Show more</button>}
          </p>
        </>
      )}
    </>
  )
}
