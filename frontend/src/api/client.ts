import { useAuthStore } from '../stores/authStore'
import type { ApiErrorBody, AuthTokens } from '../types/api'

const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')
let refreshRequest: Promise<string | null> | null = null

export class ApiError extends Error {
  readonly status: number
  readonly body: ApiErrorBody | null

  constructor(status: number, body: ApiErrorBody | null, fallback: string) {
    const detail = body?.detail
    super(typeof detail === 'string' ? detail : fallback)
    this.name = 'ApiError'
    this.status = status
    this.body = body
  }
}

function readMessage(body: ApiErrorBody | null, fallback: string) {
  if (!body) return fallback
  if (typeof body.detail === 'string') return body.detail
  const firstFieldError = Object.entries(body).find(([, value]) => Array.isArray(value))
  if (firstFieldError) {
    const [field, errors] = firstFieldError
    const message = (errors as unknown[]).find((error) => typeof error === 'string')
    if (typeof message === 'string') return `${field}: ${message}`
  }
  return fallback
}

async function parseResponse<T>(response: Response): Promise<T> {
  if (response.status === 204 || response.status === 205) return undefined as T
  const contentType = response.headers.get('content-type') || ''
  const body = contentType.includes('application/json')
    ? ((await response.json()) as ApiErrorBody)
    : null
  if (!response.ok) {
    throw new ApiError(response.status, body, readMessage(body, 'The request could not be completed.'))
  }
  return body as T
}

async function refreshAccessToken(): Promise<string | null> {
  if (refreshRequest) return refreshRequest
  const refresh = useAuthStore.getState().tokens?.refresh
  if (!refresh) return null

  refreshRequest = (async () => {
    try {
      const response = await fetch(`${apiBaseUrl}/auth/refresh/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh }),
      })
      if (!response.ok) throw new Error('Refresh token was rejected.')
      const tokens = (await response.json()) as Partial<AuthTokens>
      if (!tokens.access || !tokens.refresh) throw new Error('Token response was incomplete.')
      useAuthStore.getState().setTokens({ access: tokens.access, refresh: tokens.refresh })
      return tokens.access
    } catch {
      useAuthStore.getState().clear()
      return null
    } finally {
      refreshRequest = null
    }
  })()
  return refreshRequest
}

export interface RequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown
  authenticated?: boolean
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { body, authenticated = true, headers: suppliedHeaders, ...init } = options
  const headers = new Headers(suppliedHeaders)
  if (body !== undefined) headers.set('Content-Type', 'application/json')
  let access = authenticated ? useAuthStore.getState().tokens?.access : undefined
  if (access) headers.set('Authorization', `Bearer ${access}`)

  const response = await fetch(`${apiBaseUrl}${path}`, {
    ...init,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  })

  if (response.status === 401 && authenticated && !path.startsWith('/auth/')) {
    access = await refreshAccessToken() ?? undefined
    if (access) {
      headers.set('Authorization', `Bearer ${access}`)
      const retriedResponse = await fetch(`${apiBaseUrl}${path}`, {
        ...init,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
      })
      return parseResponse<T>(retriedResponse)
    }
  }

  return parseResponse<T>(response)
}
