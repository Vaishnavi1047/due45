import { useEffect, useState } from 'react'
import { api, useApi } from '../api.js'
import { Loading } from '../parts.jsx'

const EMPTY = { name: '', udyam_number: '', size: 'micro', is_trader: false, upi_id: '', bank_details: '' }

export default function Settings({ version, changed }) {
  const { data, error } = useApi('/settings?v=' + version)
  const [form, setForm] = useState(null)
  const [say, setSay] = useState({})
  useEffect(() => { if (data !== undefined) setForm(data ?? EMPTY) }, [data])
  if (!form) return <Loading error={error} />
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  async function save(e) {
    e.preventDefault()
    try {
      await api('/settings', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(form) })
      setSay({ ok: 'Saved. Waiting drafts were rewritten to match.' }); changed()
    } catch (err) { setSay({ bad: err.message }) }
  }
  const covered = form.size !== 'medium' && !form.is_trader

  return (
    <>
      <h1>Your business</h1>
      <p className={'cover ' + (covered ? 'yes' : 'no')}>
        {covered
          ? <>The MSME payment law covers you. Late buyers owe {(3 * (data?.bank_rate ?? 0)).toFixed(2)}% interest, which is 3 times the Bank Rate.</>
          : <>The MSME payment law does not cover medium businesses or traders. Dues45 sends reminders without any legal or tax text.</>}
      </p>
      <form className="settings" onSubmit={save}>
        <label>Business name<input required value={form.name} onChange={set('name')} /></label>
        <label>Udyam number<input required placeholder="UDYAM-UP-00-0000000" value={form.udyam_number} onChange={set('udyam_number')} /></label>
        <label>Size on your Udyam certificate
          <select value={form.size} onChange={set('size')}><option value="micro">Micro</option><option value="small">Small</option><option value="medium">Medium</option></select>
        </label>
        <label className="check"><input type="checkbox" checked={form.is_trader} onChange={set('is_trader')} /> We only buy and resell goods (trader)</label>
        <label>UPI ID<input required value={form.upi_id} onChange={set('upi_id')} /></label>
        <label>Bank details for bills above ₹1 lakh<input value={form.bank_details} onChange={set('bank_details')} /></label>
        <button>Save</button>
        {say.ok && <p role="status">{say.ok}</p>}
        {say.bad && <p className="error" role="alert">{say.bad}</p>}
      </form>
    </>
  )
}
