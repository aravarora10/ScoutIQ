import type { PlayerDetail, RoleOption, ScoutResponse } from './types'

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || 'http://127.0.0.1:8000'

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      headers: {
        'Content-Type': 'application/json',
        ...(init?.headers ?? {}),
      },
      ...init,
    })
  } catch {
    if (init?.signal?.aborted) {
      throw new ApiError('Scouting took too long. Please try again in a moment.', 504)
    }
    throw new ApiError(
      'Could not connect to the ScoutIQ backend. Make sure the FastAPI server is running on http://127.0.0.1:8000.',
      0,
    )
  }

  if (!response.ok) {
    let detail = `Request failed (${response.status})`
    try {
      const payload = (await response.json()) as { detail?: string }
      if (typeof payload.detail === 'string' && payload.detail.trim()) {
        detail = payload.detail
      }
    } catch {
      // Keep generic message when body isn't JSON
    }
    throw new ApiError(detail, response.status)
  }

  return (await response.json()) as T
}

export function scoutPlayers(query: string): Promise<ScoutResponse> {
  return requestJson<ScoutResponse>('/scout', {
    method: 'POST',
    signal: AbortSignal.timeout(15000),
    body: JSON.stringify({ request: query }),
  })
}

export function fetchPlayerDetail(playerId: number): Promise<PlayerDetail> {
  return requestJson<PlayerDetail>(`/players/${playerId}`)
}

export function fetchRoles(): Promise<{ roles: RoleOption[] }> {
  return requestJson<{ roles: RoleOption[] }>('/roles')
}

export function checkHealth(): Promise<{ status: string; latest_season: number }> {
  return requestJson('/health')
}
