import { api } from '@/lib/api'
import type { DashboardMetrics, TrendDataPoint, CostBreakdown } from '@/types'

export interface TrendsParams {
  period?: '7d' | '30d' | '90d'
  granularity?: 'day' | 'week'
}

export interface CostParams {
  period?: '7d' | '30d' | '90d'
}

export const analyticsService = {
  getDashboard(): Promise<DashboardMetrics> {
    return api.get<DashboardMetrics>('/analytics/dashboard')
  },

  getTrends(params?: TrendsParams): Promise<TrendDataPoint[]> {
    return api.get<TrendDataPoint[]>('/analytics/trends', params)
  },

  getCosts(params?: CostParams): Promise<CostBreakdown> {
    return api.get<CostBreakdown>('/analytics/costs', params)
  },

  getUsage(): Promise<{ api_calls: number; videos_processed: number; storage_gb: number }> {
    return api.get('/analytics/usage')
  },
}
