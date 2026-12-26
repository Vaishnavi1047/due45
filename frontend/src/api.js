// Every call to the Python backend goes through this file.
import { useCallback, useEffect, useState } from 'react'

export async function api(path, options) {
  const reply = await fetch('/api' + path, options)
  const data = await reply.json().catch(() => null)
  if (!reply.ok) {
    const detail = data?.detail
    throw new Error(typeof detail === 'string' ? detail : detail?.[0]?.msg ?? 'The server did not answer. Is Python running?')
  }
  return data
}

export const post = (path) => api(path, { method: 'POST' })

// Loads data for a page. Returns the data, an error text and a reload function.
export function useApi(path) {
  const [state, setState] = useState({})
  const load = useCallback(() => {
    let current = true
    api(path).then(
      (data) => current && setState({ data }),
      (e) => current && setState({ error: e.message }),
    )
    return () => { current = false } // ignore the answer if the page has moved on
  }, [path])
  useEffect(load, [load])
  return { ...state, reload: load }
}

export const rupees = (n) => '₹' + Math.round(n).toLocaleString('en-IN')
export const lakh = (n) =>
  Math.abs(n) >= 1e7 ? `₹${(n / 1e7).toFixed(2)} crore` : Math.abs(n) >= 1e5 ? `₹${(n / 1e5).toFixed(1)} lakh` : rupees(n)
export const percent = (n) => Math.round(n * 100) + '%'
export const day = (iso) =>
  new Date(iso + 'T00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })

export const channelName = (c) => c.replace('whatsapp', 'WhatsApp').replace('+', ' and ')

export const STEP_NAMES = {
  pay_link: 'Pay link', nudge: 'Friendly nudge', tax_note: 'Tax-cost note', recourse: 'Formal recourse',
}
