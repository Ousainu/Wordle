const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export class ApiError extends Error {
  constructor(message, { status, code } = {}) {
    super(message)
    this.status = status
    this.code = code
  }
}

async function request(path, options = {}) {
  let res
  try {
    res = await fetch(`${API_URL}${path}`, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    })
  } catch {
    throw new ApiError("Can't reach the server. Is the backend running?", { code: 'network' })
  }

  if (res.status === 204) return null
  const body = await res.json().catch(() => null)
  if (!res.ok) {
    // Our errors are {detail, code}; FastAPI validation errors are {detail: [{msg}]}.
    const detail = Array.isArray(body?.detail)
      ? body.detail[0]?.msg?.replace(/^Value error, /, '')
      : body?.detail
    throw new ApiError(detail || `Request failed (${res.status})`, {
      status: res.status,
      code: body?.code,
    })
  }
  return body
}

export const api = {
  listPacks: () => request('/packs'),
  createGame: ({ length, pack, hints }) =>
    request('/games', {
      method: 'POST',
      body: JSON.stringify({ word_length: length, pack, hints_enabled: hints }),
    }),
  revealHint: (id, type) =>
    request(`/games/${id}/hints`, { method: 'POST', body: JSON.stringify({ type }) }),
  getGame: (id) => request(`/games/${id}`),
  listGames: (limit = 20) => request(`/games?limit=${limit}`),
  submitGuess: (id, guess) =>
    request(`/games/${id}/guesses`, { method: 'POST', body: JSON.stringify({ guess }) }),
  deleteGame: (id) => request(`/games/${id}`, { method: 'DELETE' }),
}
