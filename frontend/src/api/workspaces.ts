import { apiRequest } from './client'
import type { Workspace, WorkspaceInput } from '../types/api'

export const workspaceApi = {
  list: () => apiRequest<Workspace[]>('/workspaces/'),
  retrieve: (id: string) => apiRequest<Workspace>(`/workspaces/${id}/`),
  create: (input: WorkspaceInput) =>
    apiRequest<Workspace>('/workspaces/', { method: 'POST', body: input }),
}
