import { api } from '@/lib/api'
import type {
  Organization,
  User,
  ApiKey,
  Webhook,
  WebhookDelivery,
  AlertConfig,
  InviteMemberFormData,
  WebhookEvent,
  SeverityLevel,
  AlertChannel,
} from '@/types'

export const organizationsService = {
  // Org
  getMe(): Promise<Organization> {
    return api.get<Organization>('/organizations/me')
  },

  updateMe(payload: Partial<Pick<Organization, 'name' | 'logo_url'>>): Promise<Organization> {
    return api.patch<Organization>('/organizations/me', payload)
  },

  // Members
  listMembers(): Promise<User[]> {
    return api.get<User[]>('/organizations/me/members')
  },

  inviteMember(payload: InviteMemberFormData): Promise<{ message: string }> {
    return api.post('/organizations/me/members/invite', payload)
  },

  updateMemberRole(userId: string, role: User['role']): Promise<User> {
    return api.patch<User>(`/organizations/me/members/${userId}`, { role })
  },

  removeMember(userId: string): Promise<void> {
    return api.delete(`/organizations/me/members/${userId}`)
  },

  // API Keys
  listApiKeys(): Promise<ApiKey[]> {
    return api.get<ApiKey[]>('/api-keys')
  },

  createApiKey(payload: { name: string; scopes: string[]; expires_at?: string }): Promise<ApiKey> {
    return api.post<ApiKey>('/api-keys', payload)
  },

  revokeApiKey(id: string): Promise<void> {
    return api.delete(`/api-keys/${id}`)
  },

  // Webhooks
  listWebhooks(): Promise<Webhook[]> {
    return api.get<Webhook[]>('/webhooks')
  },

  createWebhook(payload: {
    url: string
    description?: string
    events: WebhookEvent[]
  }): Promise<Webhook> {
    return api.post<Webhook>('/webhooks', payload)
  },

  updateWebhook(id: string, payload: Partial<Omit<Webhook, 'id'>>): Promise<Webhook> {
    return api.patch<Webhook>(`/webhooks/${id}`, payload)
  },

  testWebhook(id: string): Promise<{ success: boolean; status: number; body: string }> {
    return api.post(`/webhooks/${id}/test`)
  },

  deleteWebhook(id: string): Promise<void> {
    return api.delete(`/webhooks/${id}`)
  },

  listWebhookDeliveries(webhookId: string): Promise<WebhookDelivery[]> {
    return api.get<WebhookDelivery[]>(`/webhooks/${webhookId}/deliveries`)
  },

  // Alerts
  listAlerts(): Promise<AlertConfig[]> {
    return api.get<AlertConfig[]>('/alerts')
  },

  createAlert(payload: {
    channel: AlertChannel
    destination: string
    severity_threshold: SeverityLevel
    categories?: string[]
  }): Promise<AlertConfig> {
    return api.post<AlertConfig>('/alerts', payload)
  },

  updateAlert(id: string, payload: Partial<AlertConfig>): Promise<AlertConfig> {
    return api.patch<AlertConfig>(`/alerts/${id}`, payload)
  },

  deleteAlert(id: string): Promise<void> {
    return api.delete(`/alerts/${id}`)
  },
}
