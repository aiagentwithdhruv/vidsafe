import { api } from '@/lib/api'
import type { Policy, PolicyDryRunResult, PaginatedResponse } from '@/types'

export interface CreatePolicyPayload {
  name: string
  description?: string
  thresholds: Policy['thresholds']
  keyword_blocklist?: string[]
  keyword_allowlist?: string[]
}

export const policiesService = {
  list(): Promise<PaginatedResponse<Policy>> {
    return api.get<PaginatedResponse<Policy>>('/policies')
  },

  get(id: string): Promise<Policy> {
    return api.get<Policy>(`/policies/${id}`)
  },

  create(payload: CreatePolicyPayload): Promise<Policy> {
    return api.post<Policy>('/policies', payload)
  },

  update(id: string, payload: Partial<CreatePolicyPayload>): Promise<Policy> {
    return api.patch<Policy>(`/policies/${id}`, payload)
  },

  activate(id: string): Promise<Policy> {
    return api.post<Policy>(`/policies/${id}/activate`)
  },

  dryRun(id: string, videoIds: string[]): Promise<PolicyDryRunResult[]> {
    return api.post<PolicyDryRunResult[]>(`/policies/${id}/dry-run`, { video_ids: videoIds })
  },

  delete(id: string): Promise<void> {
    return api.delete(`/policies/${id}`)
  },
}
