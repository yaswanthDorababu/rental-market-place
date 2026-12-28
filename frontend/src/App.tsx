import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'

import { RequireAuth } from './components/RequireAuth'
import { SiteLayout } from './layouts/SiteLayout'
import { AppLayout } from './layouts/AppLayout'
import {
  ForgotPasswordPage,
  LoginPage,
  RegisterPage,
  ResendVerificationPage,
  ResetPasswordPage,
  VerifyEmailPage,
} from './pages/AuthPages'
import { HomePage } from './pages/HomePage'
import {
  AccountProfilePage,
  WorkspaceDetailPage,
  WorkspacesPage,
} from './pages/WorkspacePages'
import { useAuthStore } from './stores/authStore'
import { Button } from './components/ui/Button'
import { Link } from 'react-router-dom'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: (failureCount, error) =>
        !(error instanceof Error && 'status' in error && error.status === 401) &&
        failureCount < 1,
      refetchOnWindowFocus: true,
    },
  },
})

function NotFoundPage() {
  const signedIn = useAuthStore((state) => Boolean(state.tokens))
  return (
    <section className="not-found-page">
      <span className="section-kicker">404 · Page not found</span>
      <h1>Looks like this page took a different turn.</h1>
      <p>Try heading back to the marketplace or your account.</p>
      <Button asChild><Link to={signedIn ? '/app/workspaces' : '/'}>Back to Nearnest</Link></Button>
    </section>
  )
}

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<SiteLayout />}>
        <Route path="/" element={<HomePage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route path="/resend-verification" element={<ResendVerificationPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/app" element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          <Route index element={<Navigate to="/app/workspaces" replace />} />
          <Route path="workspaces" element={<WorkspacesPage />} />
          <Route path="workspaces/:workspaceId" element={<WorkspaceDetailPage />} />
          <Route path="profile" element={<AccountProfilePage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Route>
    </Routes>
  )
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </QueryClientProvider>
  )
}
