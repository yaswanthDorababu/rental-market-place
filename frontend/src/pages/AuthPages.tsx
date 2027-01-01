import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { z } from 'zod'

import { authApi } from '../api/auth'
import { ApiError } from '../api/client'
import { AuthFrame } from '../components/AuthFrame'
import { Button } from '../components/ui/Button'
import { Field, FieldLabel } from '../components/ui/Field'
import { useAuthStore } from '../stores/authStore'
import type { Account, AuthTokens } from '../types/api'

function ServerError({ message }: { message: string }) {
  if (!message) return null
  return <div className="form-alert form-alert-error" role="alert">{message}</div>
}

function useServerError() {
  const [error, setError] = useState('')
  function displayError(cause: unknown) {
    setError(
      cause instanceof ApiError
        ? cause.message
        : 'We could not reach the service. Check your connection and try again.',
    )
  }
  return { error, setError, displayError }
}

const loginSchema = z.object({
  email: z.email('Enter a valid email address.'),
  password: z.string().min(1, 'Enter your password.'),
})
type LoginValues = z.infer<typeof loginSchema>

export function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const signoutNotice =
    location.state &&
    typeof location.state === 'object' &&
    'notice' in location.state &&
    typeof location.state.notice === 'string'
      ? location.state.notice
      : ''
  const setTokens = useAuthStore((state) => state.setTokens)
  const setAccount = useAuthStore((state) => state.setAccount)
  const { error, setError, displayError } = useServerError()
  const [submitting, setSubmitting] = useState(false)
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginValues>({ resolver: zodResolver(loginSchema) })

  async function submit(values: LoginValues) {
    setSubmitting(true)
    setError('')
    try {
      const tokens: AuthTokens = await authApi.login(values.email, values.password)
      setTokens(tokens)
      const account: Account = await authApi.me()
      setAccount(account)
      navigate('/app/workspaces', { replace: true })
    } catch (cause) {
      useAuthStore.getState().clear()
      displayError(cause)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthFrame title="Welcome back." description="Sign in with your verified email to continue.">
      <form className="auth-form" onSubmit={handleSubmit(submit)} noValidate>
        {signoutNotice && <div className="form-alert" role="status">{signoutNotice}</div>}
        <div className="form-field">
          <FieldLabel htmlFor="email" required>Email address</FieldLabel>
          <Field id="email" type="email" autoComplete="email" placeholder="you@example.com" {...register('email')} aria-invalid={Boolean(errors.email)} />
          {errors.email && <span className="field-error">{errors.email.message}</span>}
        </div>
        <div className="form-field">
          <div className="field-label-row">
            <FieldLabel htmlFor="password" required>Password</FieldLabel>
            <Link to="/forgot-password">Forgot password?</Link>
          </div>
          <Field id="password" type="password" autoComplete="current-password" placeholder="Your password" {...register('password')} aria-invalid={Boolean(errors.password)} />
          {errors.password && <span className="field-error">{errors.password.message}</span>}
        </div>
        <ServerError message={error} />
        <Button className="w-full" size="lg" type="submit" disabled={submitting}>
          {submitting ? 'Signing in…' : 'Sign in'}
        </Button>
      </form>
      <p className="auth-switch">New to Nearnest? <Link to="/register">Create an account</Link></p>
    </AuthFrame>
  )
}

const registrationSchema = z.object({
  first_name: z.string().trim().max(150, 'Use 150 characters or fewer.'),
  last_name: z.string().trim().max(150, 'Use 150 characters or fewer.'),
  email: z.email('Enter a valid email address.'),
  password: z.string().min(8, 'Use at least 8 characters.'),
})
type RegistrationValues = z.infer<typeof registrationSchema>

export function RegisterPage() {
  const { error, setError, displayError } = useServerError()
  const [submittedEmail, setSubmittedEmail] = useState('')
  const [verificationEmailSent, setVerificationEmailSent] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<RegistrationValues>({
    resolver: zodResolver(registrationSchema),
    defaultValues: { first_name: '', last_name: '' },
  })

  async function submit(values: RegistrationValues) {
    setSubmitting(true)
    setError('')
    try {
      const account = await authApi.register(values)
      setSubmittedEmail(account.email)
      setVerificationEmailSent(account.verification_email_sent !== false)
    } catch (cause) {
      displayError(cause)
    } finally {
      setSubmitting(false)
    }
  }

  if (submittedEmail) {
    return (
      <AuthFrame title="Check your inbox." description="One quick step before you can sign in.">
        <div className="success-panel" role="status">
          <span className="success-icon">✓</span>
          <h2>{verificationEmailSent ? 'Verification email sent' : 'Your account is ready'}</h2>
          <p>
            {verificationEmailSent
              ? <>We sent a verification message to <strong>{submittedEmail}</strong>. Open it and follow the instructions before signing in.</>
              : <>We could not send a verification message to <strong>{submittedEmail}</strong> just now. You can request another from the resend verification page.</>}
          </p>
          {!verificationEmailSent && (
            <Link className="text-link" to="/resend-verification">Resend verification email</Link>
          )}
          {window.location.hostname === 'localhost' && (
            <a className="text-link" href="http://localhost:8025/" target="_blank" rel="noreferrer">Open local email inbox ↗</a>
          )}
        </div>
        <p className="auth-switch">Already verified? <Link to="/login">Sign in</Link></p>
      </AuthFrame>
    )
  }

  return (
    <AuthFrame title="Create your account." description="One email account for every workspace you belong to.">
      <form className="auth-form" onSubmit={handleSubmit(submit)} noValidate>
        <div className="form-row">
          <div className="form-field">
            <FieldLabel htmlFor="first_name">First name</FieldLabel>
            <Field id="first_name" autoComplete="given-name" placeholder="First name" {...register('first_name')} />
            {errors.first_name && <span className="field-error">{errors.first_name.message}</span>}
          </div>
          <div className="form-field">
            <FieldLabel htmlFor="last_name">Last name</FieldLabel>
            <Field id="last_name" autoComplete="family-name" placeholder="Last name" {...register('last_name')} />
            {errors.last_name && <span className="field-error">{errors.last_name.message}</span>}
          </div>
        </div>
        <div className="form-field">
          <FieldLabel htmlFor="email" required>Email address</FieldLabel>
          <Field id="email" type="email" autoComplete="email" placeholder="you@example.com" {...register('email')} aria-invalid={Boolean(errors.email)} />
          {errors.email && <span className="field-error">{errors.email.message}</span>}
        </div>
        <div className="form-field">
          <FieldLabel htmlFor="password" required>Password</FieldLabel>
          <Field id="password" type="password" autoComplete="new-password" placeholder="At least 8 characters" {...register('password')} aria-invalid={Boolean(errors.password)} />
          {errors.password && <span className="field-error">{errors.password.message}</span>}
          <span className="field-hint">Use a unique password you don’t use elsewhere.</span>
        </div>
        <ServerError message={error} />
        <Button className="w-full" size="lg" type="submit" disabled={submitting}>
          {submitting ? 'Creating account…' : 'Create account'}
        </Button>
        <p className="legal-note">By continuing, you agree to use Nearnest responsibly. Platform terms will be shown before marketplace transactions are introduced.</p>
      </form>
      <p className="auth-switch">Already have an account? <Link to="/login">Sign in</Link></p>
    </AuthFrame>
  )
}

const emailSchema = z.object({ email: z.email('Enter a valid email address.') })
type EmailValues = z.infer<typeof emailSchema>

export function ForgotPasswordPage() {
  const { error, setError, displayError } = useServerError()
  const [submitted, setSubmitted] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<EmailValues>({ resolver: zodResolver(emailSchema) })

  async function submit(values: EmailValues) {
    setSubmitting(true)
    setError('')
    try {
      await authApi.requestPasswordReset(values.email)
      setSubmitted(true)
    } catch (cause) {
      displayError(cause)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthFrame title="Reset your password." description="We’ll send a secure reset link if an active account matches that email.">
      {submitted ? (
        <div className="success-panel" role="status">
          <span className="success-icon">✓</span>
          <h2>Check your inbox</h2>
          <p>If an active account matches that email, password reset instructions are on their way.</p>
          {window.location.hostname === 'localhost' && (
            <a className="text-link" href="http://localhost:8025/" target="_blank" rel="noreferrer">Open local email inbox ↗</a>
          )}
        </div>
      ) : (
        <form className="auth-form" onSubmit={handleSubmit(submit)} noValidate>
          <div className="form-field">
            <FieldLabel htmlFor="email" required>Email address</FieldLabel>
            <Field id="email" type="email" autoComplete="email" placeholder="you@example.com" {...register('email')} aria-invalid={Boolean(errors.email)} />
            {errors.email && <span className="field-error">{errors.email.message}</span>}
          </div>
          <ServerError message={error} />
          <Button className="w-full" size="lg" type="submit" disabled={submitting}>
            {submitting ? 'Sending…' : 'Send reset instructions'}
          </Button>
        </form>
      )}
      <p className="auth-switch"><Link to="/login">Back to sign in</Link></p>
    </AuthFrame>
  )
}

const tokenSchema = z.object({
  uid: z.string().trim().min(1, 'Enter the account ID from the email.'),
  token: z.string().trim().min(1, 'Enter the one-time token from the email.'),
})
type TokenValues = z.infer<typeof tokenSchema>

export function VerifyEmailPage() {
  const [searchParams] = useSearchParams()
  const { error, setError, displayError } = useServerError()
  const [verified, setVerified] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<TokenValues>({
    resolver: zodResolver(tokenSchema),
    defaultValues: { uid: searchParams.get('uid') ?? '', token: searchParams.get('token') ?? '' },
  })

  async function submit(values: TokenValues) {
    setSubmitting(true)
    setError('')
    try {
      await authApi.verifyEmail(values)
      setVerified(true)
    } catch (cause) {
      displayError(cause)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthFrame title={verified ? 'You’re verified.' : 'Verify your email.'} description={verified ? 'Your account is ready for sign-in.' : 'Enter the account ID and one-time token from your verification email.'}>
      {verified ? (
        <div className="success-panel" role="status">
          <span className="success-icon">✓</span>
          <h2>Email verified</h2>
          <p>You can now sign in and create or join workspaces.</p>
          <Button className="w-full" asChild><Link to="/login">Continue to sign in</Link></Button>
        </div>
      ) : (
        <form className="auth-form" onSubmit={handleSubmit(submit)} noValidate>
          <div className="form-field">
            <FieldLabel htmlFor="uid" required>Account ID</FieldLabel>
            <Field id="uid" autoComplete="off" placeholder="From your verification email" {...register('uid')} />
            {errors.uid && <span className="field-error">{errors.uid.message}</span>}
          </div>
          <div className="form-field">
            <FieldLabel htmlFor="token" required>One-time token</FieldLabel>
            <Field id="token" autoComplete="off" placeholder="Paste the token from your email" {...register('token')} />
            {errors.token && <span className="field-error">{errors.token.message}</span>}
          </div>
          <ServerError message={error} />
          <Button className="w-full" size="lg" type="submit" disabled={submitting}>
            {submitting ? 'Verifying…' : 'Verify email'}
          </Button>
        </form>
      )}
      <p className="auth-switch">Need a new verification message? <Link to="/resend-verification">Resend email</Link></p>
    </AuthFrame>
  )
}

export function ResendVerificationPage() {
  const { error, setError, displayError } = useServerError()
  const [submitted, setSubmitted] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<EmailValues>({ resolver: zodResolver(emailSchema) })

  async function submit(values: EmailValues) {
    setSubmitting(true)
    setError('')
    try {
      await authApi.resendVerification(values.email)
      setSubmitted(true)
    } catch (cause) {
      displayError(cause)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthFrame title="Resend verification." description="Enter your email and we’ll send instructions if the account needs verification.">
      {submitted ? (
        <div className="success-panel" role="status">
          <span className="success-icon">✓</span>
          <h2>Request received</h2>
          <p>If your account needs verification, a message is on its way.</p>
          {window.location.hostname === 'localhost' && (
            <a className="text-link" href="http://localhost:8025/" target="_blank" rel="noreferrer">Open local email inbox ↗</a>
          )}
        </div>
      ) : (
        <form className="auth-form" onSubmit={handleSubmit(submit)} noValidate>
          <div className="form-field">
            <FieldLabel htmlFor="email" required>Email address</FieldLabel>
            <Field id="email" type="email" autoComplete="email" placeholder="you@example.com" {...register('email')} />
            {errors.email && <span className="field-error">{errors.email.message}</span>}
          </div>
          <ServerError message={error} />
          <Button className="w-full" size="lg" type="submit" disabled={submitting}>
            {submitting ? 'Sending…' : 'Resend verification'}
          </Button>
        </form>
      )}
      <p className="auth-switch"><Link to="/login">Back to sign in</Link></p>
    </AuthFrame>
  )
}

const passwordResetSchema = tokenSchema.extend({
  new_password: z.string().min(8, 'Use at least 8 characters.'),
})
type PasswordResetValues = z.infer<typeof passwordResetSchema>

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams()
  const { error, setError, displayError } = useServerError()
  const [reset, setReset] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<PasswordResetValues>({
    resolver: zodResolver(passwordResetSchema),
    defaultValues: { uid: searchParams.get('uid') ?? '', token: searchParams.get('token') ?? '' },
  })

  async function submit(values: PasswordResetValues) {
    setSubmitting(true)
    setError('')
    try {
      await authApi.confirmPasswordReset(values)
      setReset(true)
    } catch (cause) {
      displayError(cause)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthFrame title={reset ? 'Password updated.' : 'Choose a new password.'} description={reset ? 'Your password has been changed.' : 'Use the account ID and one-time token from your reset email.'}>
      {reset ? (
        <div className="success-panel" role="status">
          <span className="success-icon">✓</span>
          <h2>You’re all set</h2>
          <p>Your previous refresh sessions have been revoked. Sign in with your new password.</p>
          <Button className="w-full" asChild><Link to="/login">Continue to sign in</Link></Button>
        </div>
      ) : (
        <form className="auth-form" onSubmit={handleSubmit(submit)} noValidate>
          <div className="form-field">
            <FieldLabel htmlFor="uid" required>Account ID</FieldLabel>
            <Field id="uid" autoComplete="off" placeholder="From your reset email" {...register('uid')} />
            {errors.uid && <span className="field-error">{errors.uid.message}</span>}
          </div>
          <div className="form-field">
            <FieldLabel htmlFor="token" required>One-time token</FieldLabel>
            <Field id="token" autoComplete="off" placeholder="Paste the token from your email" {...register('token')} />
            {errors.token && <span className="field-error">{errors.token.message}</span>}
          </div>
          <div className="form-field">
            <FieldLabel htmlFor="new_password" required>New password</FieldLabel>
            <Field id="new_password" type="password" autoComplete="new-password" placeholder="At least 8 characters" {...register('new_password')} />
            {errors.new_password && <span className="field-error">{errors.new_password.message}</span>}
          </div>
          <ServerError message={error} />
          <Button className="w-full" size="lg" type="submit" disabled={submitting}>
            {submitting ? 'Updating…' : 'Update password'}
          </Button>
        </form>
      )}
      <p className="auth-switch"><Link to="/login">Back to sign in</Link></p>
    </AuthFrame>
  )
}
