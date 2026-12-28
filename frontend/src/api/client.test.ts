import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiRequest, ApiError } from './client'
import { useAuthStore } from '../stores/authStore'

describe('apiRequest', () => {
  afterEach(() => {
    useAuthStore.getState().clear()
    vi.unstubAllGlobals()
  })

  it('rotates an expired access token and retries an authenticated request', async () => {
    useAuthStore.getState().setTokens({ access: 'expired', refresh: 'refresh-old' })
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response('{}', { status: 401 }))
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ access: 'access-new', refresh: 'refresh-new' }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ id: 'user-1' }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      )
    vi.stubGlobal('fetch', fetchMock)

    const result = await apiRequest<{ id: string }>('/me/')

    expect(result).toEqual({ id: 'user-1' })
    expect(fetchMock).toHaveBeenCalledTimes(3)
    expect(fetchMock.mock.calls[1][0]).toContain('/auth/refresh/')
    expect(new Headers(fetchMock.mock.calls[2][1]?.headers).get('Authorization')).toBe(
      'Bearer access-new',
    )
    expect(useAuthStore.getState().tokens?.refresh).toBe('refresh-new')
  })

  it('clears the in-memory session when refresh is rejected', async () => {
    useAuthStore.getState().setTokens({ access: 'expired', refresh: 'invalid' })
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response('{}', { status: 401 }))
      .mockResolvedValueOnce(new Response('{}', { status: 401 }))
    vi.stubGlobal('fetch', fetchMock)

    await expect(apiRequest('/me/')).rejects.toMatchObject({ status: 401 })
    expect(useAuthStore.getState().tokens).toBeNull()
  })

  it('surfaces structured DRF validation errors', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ email: ['Enter a valid email address.'] }), {
          status: 400,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    )

    await expect(
      apiRequest('/auth/register/', { method: 'POST', authenticated: false }),
    ).rejects.toMatchObject({
      name: 'ApiError',
      status: 400,
      message: 'email: Enter a valid email address.',
    } satisfies Partial<ApiError>)
  })
})
