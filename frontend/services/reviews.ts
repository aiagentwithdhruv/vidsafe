import { api } from '@/lib/api'
import type {
  ReviewItem,
  ReviewDecisionPayload,
  ModerationDecisionRecord,
  PaginatedResponse,
} from '@/types'

export interface ReviewListParams {
  page?: number
  per_page?: number
  status?: string
  severity?: string
  assigned_to?: string
  sort?: 'priority_desc' | 'created_asc' | 'created_desc'
}

export const reviewsService = {
  list(params?: ReviewListParams): Promise<PaginatedResponse<ReviewItem>> {
    return api.get<PaginatedResponse<ReviewItem>>('/reviews', params)
  },

  get(id: string): Promise<ReviewItem> {
    return api.get<ReviewItem>(`/reviews/${id}`)
  },

  decide(id: string, payload: ReviewDecisionPayload): Promise<ModerationDecisionRecord> {
    return api.post<ModerationDecisionRecord>(`/reviews/${id}/decision`, payload)
  },

  bulkDecide(ids: string[], payload: ReviewDecisionPayload): Promise<{ updated: number }> {
    return api.post<{ updated: number }>('/reviews/bulk-decision', { ids, ...payload })
  },

  assign(id: string, userId: string): Promise<ReviewItem> {
    return api.patch<ReviewItem>(`/reviews/${id}/assign`, { user_id: userId })
  },

  escalate(id: string, reason: string): Promise<ReviewItem> {
    return api.post<ReviewItem>(`/reviews/${id}/escalate`, { reason })
  },
}
