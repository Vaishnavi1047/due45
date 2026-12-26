import { useEffect, useState } from 'react'
import { day, post, useApi } from './api.js'
import Overview from './pages/Overview.jsx'
import Invoices from './pages/Invoices.jsx'
import InvoiceDetail from './pages/InvoiceDetail.jsx'
import FollowUps from './pages/FollowUps.jsx'
import Import from './pages/Import.jsx'
import Model from './pages/Model.jsx'
import Settings from './pages/Settings.jsx'
import Pay from './pages/Pay.jsx'

// The part of the address after # decides which page is shown: #/invoices, #/pay/abc...
function useRoute() {
  const read = () => window.location.hash.replace(/^#\/?/, '').split('/')
  const [route, setRoute] = useState(read)
  useEffect(() => {
    const changed = () => { setRoute(read()); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', changed)
    return () => window.removeEventListener('hashchange', changed)
  }, [])
  return route
}

const PAGES = [
  ['', 'Overview', Overview], ['invoices', 'Invoices', Invoices], ['followups', 'Follow-ups', FollowUps],
  ['import', 'Add invoices', Import], ['model', 'Prediction', Model], ['settings', 'Settings', Settings],
]

export default function App() {
  const [page, id] = useRoute()
  if (page === 'pay') return <Pay token={id} /> // buyers see only this page
  return <Owner page={page} id={id} />
}

function Owner({ page, id }) {
  const [version, setVersion] = useState(0) // goes up by 1 when the data changed; pages then load again
  const [busy, setBusy] = useState('')
  const [notice, setNotice] = useState('')
  const { data, error, reload } = useApi('/dashboard')
  const changed = () => { reload(); setVersion((v) => v + 1) }

  async function run(label, path, say) {
    setBusy(label)
    setNotice('')
    try { setNotice(say(await post(path))); changed() } catch (e) { setNotice(e.message) }
    setBusy('')
  }

  const Page = page === 'invoice' ? InvoiceDetail : PAGES.find((p) => p[0] === page)?.[2] ?? Overview
  return (
    <div className="shell">
      <nav aria-label="Main">
        <a className="logo" href="#/">Dues<b>45</b></a>
        {PAGES.map(([path, name]) => (
          <a key={path} href={'#/' + path} aria-current={page === path || (page === 'invoice' && path === 'invoices') ? 'page' : undefined}>
            {name}{path === 'followups' && data?.waiting > 0 && <span className="count">{data.waiting}</span>}
          </a>
        ))}
      </nav>
      <main>
        {data?.demo && (
          <div className="demo">
            <span>Demo data. Today is <b>{day(data.today)}</b></span>
            <button disabled={!!busy} onClick={() => run('advance', '/demo/advance?days=7', (r) =>
              `7 days passed: ${r.paid} invoices were paid, ${r.sent} messages sent, ${r.waiting} new drafts need you.`)}>
              {busy === 'advance' ? 'Moving time…' : 'Advance 7 days'}
            </button>
            <button className="quiet" disabled={!!busy} onClick={() => run('reset', '/demo/reset', () => 'The demo is back at the start.')}>
              {busy === 'reset' ? 'Rebuilding, about 20 seconds…' : 'Reset demo'}
            </button>
          </div>
        )}
        <p className="notice" role="status">{notice || error}</p>
        <Page key={page + id} id={id} version={version} dashboard={data} changed={changed} />
      </main>
    </div>
  )
}
