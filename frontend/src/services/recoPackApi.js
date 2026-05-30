import { API_BASE } from '../api'
import { FASHIONAI_SESSION_KEY } from './morphoApi'

const RECO_API_BASE = process.env.REACT_APP_RECO_API_BASE || 'http://localhost:8000'

export const FASHIONAI_VIEWED_KEY = 'fashionai_viewed_products'

export function getSessionId() {
  let v = localStorage.getItem(FASHIONAI_SESSION_KEY)
  if (!v) {
    v = `sess_${Math.random().toString(36).slice(2, 10)}`
    localStorage.setItem(FASHIONAI_SESSION_KEY, v)
  }
  return v
}

export function recordProductView(productId) {
  try {
    const raw = localStorage.getItem(FASHIONAI_VIEWED_KEY)
    const viewed = raw ? JSON.parse(raw) : []
    if (!viewed.includes(String(productId))) {
      viewed.push(String(productId))
      localStorage.setItem(FASHIONAI_VIEWED_KEY, JSON.stringify(viewed))
    }
  } catch (_) {}
}

export function getViewedCount() {
  try {
    const raw = localStorage.getItem(FASHIONAI_VIEWED_KEY)
    return raw ? JSON.parse(raw).length : 0
  } catch (_) { return 0 }
}

export async function trackRecoEvent({ sessionId, productId, eventType = 'view' }) {
  const res = await fetch(`${RECO_API_BASE}/api/reco-pack/session/event`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, product_id: productId, event_type: eventType }),
  })
  const data = await res.json()
  if (!res.ok) throw new Error(data.detail || 'Failed to track event')
  return data
}

export async function fetchRecoPack({ sessionId, seedProductId, budget, template }) {
  const res = await fetch(`${RECO_API_BASE}/api/reco-pack/recommend`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      session_id:      sessionId || null,
      seed_product_id: seedProductId || null,
      budget:          typeof budget === 'number' ? budget : null,
      template:        template || null,
    }),
  })
  const data = await res.json()
  if (!res.ok) throw new Error(data.detail || 'Failed to load recommended pack')
  return data
}
