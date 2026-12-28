import { create } from 'zustand'

import type { Account, AuthTokens } from '../types/api'

interface AuthState {
  tokens: AuthTokens | null
  account: Account | null
  setTokens: (tokens: AuthTokens) => void
  setAccount: (account: Account | null) => void
  clear: () => void
}

export const useAuthStore = create<AuthState>((set) => ({
  tokens: null,
  account: null,
  setTokens: (tokens) => set({ tokens }),
  setAccount: (account) => set({ account }),
  clear: () => set({ tokens: null, account: null }),
}))
