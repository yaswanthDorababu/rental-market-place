import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Building2, CircleUserRound, Plus, Store } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useParams } from 'react-router-dom'
import { z } from 'zod'

import { authApi } from '../api/auth'
import { ApiError } from '../api/client'
import { workspaceApi } from '../api/workspaces'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Field, FieldLabel } from '../components/ui/Field'
import { useAuthStore } from '../stores/authStore'
import type { Workspace, WorkspaceInput } from '../types/api'

const workspaceSchema = z.object({
  kind: z.enum(['individual', 'business']),
  display_name: z.string().trim().min(1, 'Enter a workspace name.').max(160, 'Use 160 characters or fewer.'),
})
type WorkspaceValues = z.infer<typeof workspaceSchema>

function WorkspaceCard({ workspace }: { workspace: Workspace }) {
  const Icon = workspace.kind === 'individual' ? CircleUserRound : Building2
  return (
    <Link className="workspace-card-link" to={`/app/workspaces/${workspace.id}`}>
      <Card className="workspace-card">
        <div className={`workspace-icon workspace-icon-${workspace.kind}`}><Icon size={20} /></div>
        <div className="workspace-card-copy">
          <span className="workspace-kind">{workspace.kind} workspace</span>
          <h2>{workspace.display_name}</h2>
          <span className={`status-pill status-${workspace.status}`}>{workspace.status}</span>
        </div>
        <span className="workspace-arrow"><ArrowRight size={17} /></span>
      </Card>
    </Link>
  )
}

export function WorkspacesPage() {
  const queryClient = useQueryClient()
  const account = useAuthStore((state) => state.account)
  const [showCreate, setShowCreate] = useState(false)
  const [formError, setFormError] = useState('')
  const workspaceQuery = useQuery({ queryKey: ['workspaces'], queryFn: workspaceApi.list })
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<WorkspaceValues>({
    resolver: zodResolver(workspaceSchema),
    defaultValues: { kind: 'individual', display_name: '' },
  })
  const createWorkspace = useMutation({
    mutationFn: (input: WorkspaceInput) => workspaceApi.create(input),
    onSuccess: (workspace) => {
      queryClient.setQueryData<Workspace[]>(['workspaces'], (current = []) => [workspace, ...current])
      reset()
      setFormError('')
      setShowCreate(false)
    },
    onError: (error: unknown) => {
      setFormError(
        error instanceof ApiError
          ? error.message
          : 'We could not create your workspace. Check your connection and try again.',
      )
    },
  })

  function submit(values: WorkspaceValues) {
    setFormError('')
    createWorkspace.mutate(values)
  }

  return (
    <div className="dashboard-page">
      <div className="dashboard-heading">
        <div>
          <span className="section-kicker">Your account</span>
          <h1>Your workspaces</h1>
          <p>One account can belong to more than one workspace. Choose where you want to work.</p>
        </div>
        <Button onClick={() => setShowCreate((visible) => !visible)}>
          <Plus size={17} /> Create workspace
        </Button>
      </div>

      {workspaceQuery.isPending && (
        <div className="inline-loading" role="status"><span className="spinner" /> Loading your workspaces…</div>
      )}
      {workspaceQuery.isError && (
        <div className="form-alert form-alert-error" role="alert">
          Could not load workspaces. Refresh the page or sign in again.
          <Button className="mt-3" variant="secondary" size="sm" onClick={() => void workspaceQuery.refetch()}>Try again</Button>
        </div>
      )}
      {workspaceQuery.data && workspaceQuery.data.length > 0 && (
        <div className="workspace-grid">
          {workspaceQuery.data.map((workspace) => <WorkspaceCard key={workspace.id} workspace={workspace} />)}
        </div>
      )}
      {workspaceQuery.data?.length === 0 && !showCreate && (
        <Card className="empty-state">
          <span className="empty-state-icon"><Store size={24} /></span>
          <h2>Your first workspace starts here</h2>
          <p>Create an individual or business workspace to manage your future rental activity.</p>
          {!account?.email_verified && <p className="verify-reminder">Verify your email before creating a workspace.</p>}
          <Button onClick={() => setShowCreate(true)}>Create your first workspace <ArrowRight size={16} /></Button>
        </Card>
      )}

      {showCreate && (
        <Card className="create-workspace-card">
          <div className="create-form-heading">
            <div className="workspace-icon workspace-icon-individual"><Plus size={20} /></div>
            <div><h2>Create a workspace</h2><p>You can add more workspaces or invite members later.</p></div>
          </div>
          {!account?.email_verified && (
            <div className="form-alert form-alert-info" role="note">
              Email verification is required. <Link to="/resend-verification">Resend verification email</Link>
            </div>
          )}
          <form className="workspace-create-form" onSubmit={handleSubmit(submit)} noValidate>
            <div className="form-field">
              <FieldLabel htmlFor="kind" required>Workspace type</FieldLabel>
              <select id="kind" className="select-field" {...register('kind')}>
                <option value="individual">Individual provider</option>
                <option value="business">Business</option>
              </select>
            </div>
            <div className="form-field">
              <FieldLabel htmlFor="display_name" required>Workspace name</FieldLabel>
              <Field id="display_name" placeholder="e.g. Alex’s Rentals" {...register('display_name')} />
              {errors.display_name && <span className="field-error">{errors.display_name.message}</span>}
            </div>
            {formError && <div className="form-alert form-alert-error" role="alert">{formError}</div>}
            <div className="form-actions">
              <Button type="button" variant="quiet" onClick={() => { setShowCreate(false); setFormError('') }}>Cancel</Button>
              <Button type="submit" disabled={createWorkspace.isPending || !account?.email_verified}>
                {createWorkspace.isPending ? 'Creating…' : 'Create workspace'}
              </Button>
            </div>
          </form>
        </Card>
      )}
    </div>
  )
}

export function WorkspaceDetailPage() {
  const { workspaceId = '' } = useParams()
  const workspaceQuery = useQuery({
    queryKey: ['workspace', workspaceId],
    queryFn: () => workspaceApi.retrieve(workspaceId),
    enabled: Boolean(workspaceId),
  })

  if (workspaceQuery.isPending) {
    return <div className="inline-loading" role="status"><span className="spinner" /> Opening workspace…</div>
  }
  if (workspaceQuery.isError || !workspaceQuery.data) {
    return (
      <div className="route-error">
        <h1>Workspace unavailable</h1>
        <p>This workspace may have been removed or you may no longer have access.</p>
        <Button asChild variant="secondary"><Link to="/app/workspaces">Back to workspaces</Link></Button>
      </div>
    )
  }
  const workspace = workspaceQuery.data
  return (
    <div className="dashboard-page">
      <Link className="back-home dashboard-back" to="/app/workspaces"><ArrowRight size={15} /> All workspaces</Link>
      <div className="dashboard-heading">
        <div>
          <span className="section-kicker">{workspace.kind} workspace</span>
          <h1>{workspace.display_name}</h1>
          <p>Created {new Intl.DateTimeFormat(undefined, { dateStyle: 'long' }).format(new Date(workspace.created_at))} · {workspace.status}</p>
        </div>
        <span className={`status-pill status-${workspace.status}`}>{workspace.status}</span>
      </div>
      <Card className="phase-placeholder">
        <div className="discover-icon"><Store size={24} /></div>
        <div>
          <span className="section-kicker">Workspace access is ready</span>
          <h2>Catalog and listing tools are next.</h2>
          <p>Workspace membership and authorization are connected to the API. Listing management will become available after the approved catalog phase is implemented.</p>
          <Link to="/app/workspaces" className="text-link">Switch workspace <ArrowRight size={15} /></Link>
        </div>
      </Card>
    </div>
  )
}

export function AccountProfilePage() {
  const queryClient = useQueryClient()
  const account = useAuthStore((state) => state.account)
  const setAccount = useAuthStore((state) => state.setAccount)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const profileSchema = z.object({
    first_name: z.string().trim().max(150, 'Use 150 characters or fewer.'),
    last_name: z.string().trim().max(150, 'Use 150 characters or fewer.'),
    locale: z.string().trim().min(1, 'Enter a locale.').max(35),
    timezone: z.string().trim().min(1, 'Enter a valid IANA timezone.').max(64),
  })
  type ProfileValues = z.infer<typeof profileSchema>
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ProfileValues>({
    resolver: zodResolver(profileSchema),
    values: {
      first_name: account?.first_name ?? '',
      last_name: account?.last_name ?? '',
      locale: account?.locale ?? 'en',
      timezone: account?.timezone ?? 'UTC',
    },
  })

  async function save(values: ProfileValues) {
    setMessage('')
    setError('')
    try {
      const updated = await apiPatchProfile(values)
      setAccount(updated)
      queryClient.setQueryData(['account'], updated)
      setMessage('Your profile has been updated.')
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'We could not update your profile.')
    }
  }

  return (
    <div className="dashboard-page">
      <div className="dashboard-heading">
        <div><span className="section-kicker">Account settings</span><h1>Your profile</h1><p>Update the details used across your workspaces.</p></div>
      </div>
      <Card className="profile-card">
        <div className="profile-readonly"><span>Email address</span><b>{account?.email}</b><small>Email identity cannot be changed here.</small></div>
        <form className="profile-form" onSubmit={handleSubmit(save)} noValidate>
          <div className="form-row">
            <div className="form-field"><FieldLabel htmlFor="first_name">First name</FieldLabel><Field id="first_name" {...register('first_name')} />{errors.first_name && <span className="field-error">{errors.first_name.message}</span>}</div>
            <div className="form-field"><FieldLabel htmlFor="last_name">Last name</FieldLabel><Field id="last_name" {...register('last_name')} />{errors.last_name && <span className="field-error">{errors.last_name.message}</span>}</div>
          </div>
          <div className="form-row">
            <div className="form-field"><FieldLabel htmlFor="locale" required>Locale</FieldLabel><Field id="locale" placeholder="en" {...register('locale')} />{errors.locale && <span className="field-error">{errors.locale.message}</span>}</div>
            <div className="form-field"><FieldLabel htmlFor="timezone" required>Timezone</FieldLabel><Field id="timezone" placeholder="UTC" {...register('timezone')} />{errors.timezone && <span className="field-error">{errors.timezone.message}</span>}</div>
          </div>
          {message && <div className="form-alert form-alert-success" role="status">{message}</div>}
          {error && <div className="form-alert form-alert-error" role="alert">{error}</div>}
          <div className="form-actions"><Button type="submit" disabled={isSubmitting}>{isSubmitting ? 'Saving…' : 'Save profile'}</Button></div>
        </form>
      </Card>
    </div>
  )
}

async function apiPatchProfile(values: {
  first_name: string
  last_name: string
  locale: string
  timezone: string
}) {
  return authApi.updateProfile(values)
}
