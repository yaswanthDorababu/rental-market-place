import { useEffect } from 'react'
import { Link, Navigate, Outlet, useLocation } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'

import { authApi } from '../api/auth'
import { useAuthStore } from '../stores/authStore'
import { Button } from './ui/Button'

export function RequireAuth() {
  const location = useLocation()
  const tokens = useAuthStore((state) => state.tokens)
  const setAccount = useAuthStore((state) => state.setAccount)
  const accountQuery = useQuery({
    queryKey: ['account'],
    queryFn: authApi.me,
    enabled: Boolean(tokens),
    retry: false,
  })

  useEffect(() => {
    if (accountQuery.data) setAccount(accountQuery.data)
  }, [accountQuery.data, setAccount])

  if (!tokens) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (accountQuery.isPending) {
    return <div className="route-loading" role="status"><span className="spinner" /> Loading your account…</div>
  }
  if (accountQuery.isError) {
    return (
      <div className="route-error">
        <h1>Your session needs attention</h1>
        <p>We couldn’t confirm your account. Sign in again to continue.</p>
        <Button asChild><Link to="/login">Return to sign in</Link></Button>
      </div>
    )
  }
  return <Outlet />
}
