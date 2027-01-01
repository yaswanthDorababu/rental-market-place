export interface Account {
  id: string
  email: string
  email_verified: boolean
  first_name: string
  last_name: string
  locale: string
  timezone: string
  date_joined: string
  is_staff: boolean
  verification_email_sent?: boolean
}

export interface AuthTokens {
  access: string
  refresh: string
}

export type WorkspaceKind = 'individual' | 'business' | 'platform'

export interface Workspace {
  id: string
  kind: WorkspaceKind
  display_name: string
  status: 'active' | 'suspended'
  created_at: string
  updated_at: string
}

export interface WorkspaceInput {
  kind: Exclude<WorkspaceKind, 'platform'>
  display_name: string
}

export interface ApiErrorBody {
  detail?: string
  code?: string
  [field: string]: unknown
}
