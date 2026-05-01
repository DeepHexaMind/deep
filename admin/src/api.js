// admin/src/api.js
// Vite proxy forwards /api and /static to http://localhost:8000
export const API_BASE = ''

export async function apiFetch(path, options = {}) {
  const res = await fetch(path, options)
  if (!res.ok) throw new Error(`API error ${res.status}`)
  return res.json()
}
