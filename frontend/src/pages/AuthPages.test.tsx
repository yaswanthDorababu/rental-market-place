import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { authApi } from '../api/auth'
import { LoginPage, RegisterPage } from './AuthPages'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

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

describe('registration page', () => {
  it('keeps the new account usable and offers a verification retry after delivery failure', async () => {
    const user = userEvent.setup()
    vi.spyOn(authApi, 'register').mockResolvedValue({
      id: 'account-id',
      email: 'person@example.test',
      email_verified: false,
      first_name: '',
      last_name: '',
      locale: 'en',
      timezone: 'UTC',
      date_joined: '2026-01-01T00:00:00Z',
      is_staff: false,
      verification_email_sent: false,
    })

    render(
      <MemoryRouter>
        <RegisterPage />
      </MemoryRouter>,
    )

    await user.type(screen.getByPlaceholderText('you@example.com'), 'person@example.test')
    await user.type(screen.getByPlaceholderText('At least 8 characters'), 'Strong-Password-2027!')
    await user.click(screen.getByRole('button', { name: 'Create account' }))

    expect(await screen.findByText('Your account is ready')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Resend verification email' })).toHaveAttribute(
      'href',
      '/resend-verification',
    )
  })
})
