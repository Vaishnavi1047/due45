import { useState } from 'react'
import { api } from '../api.js'

export default function Import({ changed }) {
  const [file, setFile] = useState(null)
  const [result, setResult] = useState(null)
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)

  async function upload(e) {
    e.preventDefault()
    setBusy(true); setProblem(''); setResult(null)
    const body = new FormData()
    body.append('file', file)
    try { setResult(await api('/import', { method: 'POST', body })); changed() } catch (err) { setProblem(err.message) }
    setBusy(false)
  }

  return (
    <>
      <h1>Add invoices</h1>
      <p className="lead">Export your sales register from Tally, Excel or any billing app as a CSV file, then choose it here.</p>
      <form className="upload" onSubmit={upload}>
        <label>CSV file <input type="file" accept=".csv,text/csv" onChange={(e) => setFile(e.target.files[0])} /></label>
        <button disabled={!file || busy}>{busy ? 'Adding…' : 'Add invoices'}</button>
        <a href="/sample_invoices.csv" download>Download a sample file</a>
      </form>
      {problem && <p className="error" role="alert">{problem}</p>}
      {result && (
        <section role="status">
          <h2>{result.added} {result.added === 1 ? 'invoice' : 'invoices'} added</h2>
          {result.added > 0 && <p>Every unpaid invoice now has a risk score. <a href="#/invoices">See invoices</a></p>}
          {result.errors.length > 0 && (
            <>
              <p>{result.errors.length} {result.errors.length === 1 ? 'row was' : 'rows were'} left out. Fix them in the file and upload it again; rows already added are skipped.</p>
              <ul>{result.errors.map((e) => <li key={e.line}>Line {e.line}: {e.problem}</li>)}</ul>
            </>
          )}
        </section>
      )}
      <section>
        <h2>Columns</h2>
        <p>Needed: invoice number, date, buyer, GSTIN, amount. Tally names such as “Voucher No.” and “Particulars” also work.</p>
        <p>Useful extras: credit days (leave empty if there is no written agreement), taxable value, phone, email, industry, payment date.</p>
      </section>
    </>
  )
}
