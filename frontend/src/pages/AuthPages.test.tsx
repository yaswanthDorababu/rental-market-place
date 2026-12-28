import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { LoginPage } from './AuthPages'

describe('login page', () => {
  it('displays a notice when local sign-out succeeds but server revocation fails', () => {
    render(
      <MemoryRouter
        initialEntries={[
          {
            pathname: '/login',
            state: { notice: 'Signed out on this device, but the server could not confirm token revocation.' },
          },
        ]}
      >
        <Routes>
          <Route path="/login" element={<LoginPage />} />
        </Routes>
      </MemoryRouter>,
    )

    expect(screen.getByRole('status')).toHaveTextContent(
      'Signed out on this device, but the server could not confirm token revocation.',
    )
  })
})
