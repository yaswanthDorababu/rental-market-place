import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it } from 'vitest'

import { SiteHeader } from './SiteHeader'
import { useAuthStore } from '../stores/authStore'

describe('site navigation', () => {
  beforeEach(() => useAuthStore.getState().clear())

  it('exposes an accessible mobile navigation toggle', () => {
    render(
      <MemoryRouter>
        <SiteHeader />
      </MemoryRouter>,
    )

    const toggle = screen.getByRole('button', { name: 'Open menu' })
    fireEvent.click(toggle)

    expect(screen.getByRole('button', { name: 'Close menu' })).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByRole('navigation', { name: 'Mobile navigation' })).toBeInTheDocument()
  })
})
