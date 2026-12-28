import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it } from 'vitest'

import { RequireAuth } from './RequireAuth'
import { useAuthStore } from '../stores/authStore'

describe('protected routes', () => {
  beforeEach(() => useAuthStore.getState().clear())

  it('redirects unauthenticated visitors to sign in', async () => {
    const queryClient = new QueryClient()
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={['/app/private']}>
          <Routes>
            <Route path="/login" element={<h1>Sign in to continue</h1>} />
            <Route element={<RequireAuth />}>
              <Route path="/app/private" element={<h1>Private account</h1>} />
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    )

    expect(await screen.findByRole('heading', { name: 'Sign in to continue' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Private account' })).not.toBeInTheDocument()
  })
})
