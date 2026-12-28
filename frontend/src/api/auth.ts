import { apiRequest } from './client'
import type { Account, AuthTokens } from '../types/api'

export interface RegistrationInput {
  email: string
  password: string
  first_name: string
  last_name: string
}

export interface EmailTokenInput {
  uid: string
  token: string
}

export const authApi = {
  login: (email: string, password: string) =>
    apiRequest<AuthTokens>('/auth/token/', {
      method: 'POST',
      authenticated: false,
      body: { email, password },
    }),
  register: (input: RegistrationInput) =>
    apiRequest<Account>('/auth/register/', {
      method: 'POST',
      authenticated: false,
      body: input,
    }),
  verifyEmail: (input: EmailTokenInput) =>
    apiRequest<Account>('/auth/email/verify/', {
      method: 'POST',
      authenticated: false,
      body: input,
    }),
  resendVerification: (email: string) =>
    apiRequest<{ detail: string }>('/auth/email/resend-verification/', {
      method: 'POST',
      authenticated: false,
      body: { email },
    }),
  requestPasswordReset: (email: string) =>
    apiRequest<{ detail: string }>('/auth/password-reset/', {
      method: 'POST',
      authenticated: false,
      body: { email },
    }),
  confirmPasswordReset: (input: EmailTokenInput & { new_password: string }) =>
    apiRequest<void>('/auth/password-reset/confirm/', {
      method: 'POST',
      authenticated: false,
      body: input,
    }),
  me: () => apiRequest<Account>('/me/'),
  updateProfile: (input: Pick<Account, 'first_name' | 'last_name' | 'locale' | 'timezone'>) =>
    apiRequest<Account>('/me/', { method: 'PATCH', body: input }),
  logout: (refresh: string) =>
    apiRequest<void>('/auth/logout/', { method: 'POST', body: { refresh } }),
}
