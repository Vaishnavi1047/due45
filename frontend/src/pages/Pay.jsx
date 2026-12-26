// The page the BUYER opens from the message. Mobile first, English or Hindi.
import { useState } from 'react'
import { day, post, rupees, useApi } from '../api.js'
import { Loading } from '../parts.jsx'

const WORDS = {
  en: { to: 'Pay', bill: 'Invoice', due: 'Pay by', off: 'Early payment discount', scan: 'Scan with any UPI app', open: 'Open UPI app',
    big: 'This bill is above the usual ₹1 lakh UPI limit. Please pay by NEFT or RTGS and mention the invoice number.',
    done: 'Payment received. Thank you.', fake: 'Demo: pretend the buyer paid', other: 'हिंदी' },
  hi: { to: 'भुगतान करें', bill: 'बिल', due: 'अंतिम तारीख', off: 'जल्दी भुगतान की छूट', scan: 'किसी भी UPI ऐप से स्कैन करें', open: 'UPI ऐप खोलें',
    big: 'यह बिल UPI की सामान्य ₹1 लाख सीमा से ज़्यादा है। कृपया NEFT या RTGS से भुगतान करें और बिल नंबर लिखें।',
    done: 'भुगतान मिल गया। धन्यवाद।', fake: 'डेमो: मान लें कि भुगतान हो गया', other: 'English' },
}

export default function Pay({ token }) {
  const { data: p, error, reload } = useApi('/pay/' + token)
  const [picked, setPicked] = useState(null)
  const [problem, setProblem] = useState('')
  if (!p) return <main className="pay"><Loading error={error} /></main>
  const lang = picked ?? p.language
  const t = WORDS[lang]
  return (
    <main className="pay" lang={lang}>
      <button className="quiet lang" onClick={() => setPicked(lang === 'en' ? 'hi' : 'en')}>{t.other}</button>
      <p className="who">{p.supplier}</p>
      {p.paid ? <h1 role="status">{t.done}</h1> : <h1>{rupees(p.due)}</h1>}
      <dl className="facts">
        <div><dt>{t.bill}</dt><dd>{p.number}</dd></div>
        {!p.paid && <div><dt>{t.due}</dt><dd>{day(p.deadline)}</dd></div>}
        {p.discount > 0 && <div><dt>{t.off}</dt><dd>{rupees(p.discount)}</dd></div>}
      </dl>
      {!p.paid && (p.upi_ok ? (
        <>
          <img src={`/api/pay/${token}/qr.svg`} alt={t.scan} width="220" height="220" />
          <p>{t.scan}</p>
          <a className="button" href={p.upi_link}>{t.open}</a>
        </>
      ) : <><p>{t.big}</p><p><b>{p.bank_details}</b></p></>)}
      {!p.paid && p.demo && <button className="fake" onClick={() => post(`/pay/${token}/simulate`).then(reload, (e) => setProblem(e.message))}>{t.fake}</button>}
      {problem && <p className="error" role="alert">{problem}</p>}
    </main>
  )
}
