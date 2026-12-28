import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { HomePage } from './HomePage'

describe('marketplace homepage', () => {
  it('introduces locality-first discovery without showing fabricated inventory', () => {
    const queryClient = new QueryClient()
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <HomePage />
        </MemoryRouter>
      </QueryClientProvider>,
    )

    expect(screen.getByRole('heading', { name: /good things are closer than you think/i })).toBeInTheDocument()
    expect(screen.getByText(/no sample listings, just real local inventory/i)).toBeInTheDocument()
    expect(screen.queryByText(/₹\s?\d+/)).not.toBeInTheDocument()
  })
})
