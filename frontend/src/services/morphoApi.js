const MORPHO_API_BASE = process.env.REACT_APP_MORPHO_API_BASE || 'http://127.0.0.1:8000'

export const FASHIONAI_SESSION_KEY   = 'fashionai_session_id'
export const FASHIONAI_MORPHO_DONE_KEY = 'fashionai_morpho_done'
export const FASHIONAI_MORPHO_BT_KEY   = 'fashionai_morpho_body_type'

export function getSessionId() {
  let v = localStorage.getItem(FASHIONAI_SESSION_KEY)
  if (!v) {
    v = `sess_${Math.random().toString(36).slice(2, 10)}`
    localStorage.setItem(FASHIONAI_SESSION_KEY, v)
  }
  return v
}

export async function analyzePhoto(imageB64, sessionId = null) {
  const res = await fetch(`${MORPHO_API_BASE}/api/morpho/analyze-photo`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ image_b64: imageB64, session_id: sessionId }),
  })
  if (!res.ok) {
    let detail = `Error ${res.status}`
    try { const b = await res.json(); if (b.detail) detail = b.detail } catch (_) {}
    throw new Error(detail)
  }
  return res.json()
}

export async function analyzeQuiz(shoulder, waist, hips, sessionId = null) {
  const params = new URLSearchParams({ shoulder, waist, hips })
  if (sessionId) params.set('session_id', sessionId)
  const res = await fetch(`${MORPHO_API_BASE}/api/morpho/analyze-quiz?${params}`, { method: 'POST' })
  if (!res.ok) {
    let detail = `Error ${res.status}`
    try { const b = await res.json(); if (b.detail) detail = b.detail } catch (_) {}
    throw new Error(detail)
  }
  return res.json()
}

export async function fetchMorphoPack(bodyType, budget = null) {
  const body = { body_type: bodyType }
  if (budget != null) body.budget = budget
  const res = await fetch(`${MORPHO_API_BASE}/api/morpho/recommend`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(`Morpho recommend error: ${res.status}`)
  return res.json()
}
