// frontend/src/api.js
export const API_BASE = 'http://localhost:8000'

export async function apiFetch(path) {
  const res = await fetch(`${API_BASE}${path}`)
  if (!res.ok) throw new Error(`API error ${res.status}`)
  return res.json()
}
