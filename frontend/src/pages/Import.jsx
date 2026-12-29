import { useState } from 'react'
import { api } from '../api.js'

function parseCsv(text) {
  const rows = []
  let row = []
  let field = ''
  let quoted = false

  for (let i = 0; i < text.length; i += 1) {
    const char = text[i]
    if (quoted) {
      if (char === '"' && text[i + 1] === '"') {
        field += '"'
        i += 1
      } else if (char === '"') {
        quoted = false
      } else {
        field += char
      }
    } else if (char === '"' && field === '') {
      quoted = true
    } else if (char === ',') {
      row.push(field)
      field = ''
    } else if (char === '\n' || char === '\r') {
      if (char === '\r' && text[i + 1] === '\n') i += 1
      row.push(field)
      if (row.some((value) => value.trim())) rows.push(row)
      row = []
      field = ''
    } else {
      field += char
    }
  }

  row.push(field)
  if (row.some((value) => value.trim())) rows.push(row)
  return rows
}

function formatSize(bytes) {
  return bytes < 1024 * 1024 ? `${(bytes / 1024).toFixed(1)} KB` : `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export default function Import({ changed }) {
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [result, setResult] = useState(null)
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)

  async function selectFile(e) {
    const selected = e.target.files?.[0] ?? null
    setFile(selected)
    setPreview(null)
    setResult(null)
    setProblem('')
    if (!selected) return

    try {
      const rows = parseCsv((await selected.text()).replace(/^\uFEFF/, ''))
      setPreview({ headers: rows[0] ?? [], rows: rows.slice(1, 6), count: Math.max(rows.length - 1, 0) })
    } catch {
      setProblem('Could not preview this file. You can still try uploading it.')
    }
  }

  async function upload(e) {
    e.preventDefault()
    if (!file) return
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
      <div className="import-layout">
        <div>
          <form className="upload" onSubmit={upload}>
            <label>CSV file <input type="file" accept=".csv,text/csv" onChange={selectFile} /></label>
            <button disabled={!file || busy}>{busy ? 'Adding…' : 'Add invoices'}</button>
            <a href="/sample_invoices.csv" download>Download a sample file</a>
          </form>
          {problem && <p className="error" role="alert">{problem}</p>}
          {result && (
            <section className={'import-result' + (result.added > 0 ? ' success' : ' warning')} role="status">
              <div className="import-result-heading">
                {result.added > 0 ? (
                  <svg className="import-success-icon" viewBox="0 0 24 24" role="img" aria-label="Submitted successfully">
                    <path d="M20 6 9 17l-5-5" />
                  </svg>
                ) : <span className="import-warning-icon" aria-hidden="true">!</span>}
                <h2>{result.added > 0 ? 'Submitted successfully' : 'No invoices were added'}</h2>
              </div>
              <p>{result.added} {result.added === 1 ? 'invoice' : 'invoices'} added.</p>
              {result.added > 0 && <p>Every unpaid invoice now has a risk score. <a href="#/invoices">See invoices</a></p>}
              {result.errors.length > 0 && (
                <>
                  <p>{result.errors.length} {result.errors.length === 1 ? 'row was' : 'rows were'} left out. Fix them in the file and upload it again; rows already added are skipped.</p>
                  <ul>{result.errors.map((error) => <li key={error.line}>Line {error.line}: {error.problem}</li>)}</ul>
                </>
              )}
            </section>
          )}
        </div>
        <aside className="file-preview" aria-label="CSV file preview">
          <h2>File preview</h2>
          {!file ? <p className="muted">Choose a CSV file to preview its details here.</p> : (
            <>
              <dl className="file-details">
                <div><dt>File</dt><dd title={file.name}>{file.name}</dd></div>
                <div><dt>Size</dt><dd>{formatSize(file.size)}</dd></div>
                <div><dt>Data rows</dt><dd>{preview ? preview.count : 'Reading…'}</dd></div>
              </dl>
              {preview?.headers.length > 0 && (
                <>
                  <h3>First {Math.min(preview.rows.length, 5)} rows</h3>
                  <div className="preview-table-wrap">
                    <table className="preview-table">
                      <thead><tr>{preview.headers.map((header, index) => <th key={index}>{header || `Column ${index + 1}`}</th>)}</tr></thead>
                      <tbody>
                        {preview.rows.map((row, rowIndex) => (
                          <tr key={rowIndex}>{preview.headers.map((_, columnIndex) => <td key={columnIndex}>{row[columnIndex] ?? ''}</td>)}</tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
            </>
          )}
        </aside>
      </div>
      <section>
        <h2>Columns</h2>
        <p>Needed: invoice number, date, buyer, GSTIN, amount. Tally names such as “Voucher No.” and “Particulars” also work.</p>
        <p>Useful extras: credit days (leave empty if there is no written agreement), taxable value, phone, email, industry, payment date.</p>
      </section>
    </>
  )
}
