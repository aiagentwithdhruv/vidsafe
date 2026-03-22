'use client'

import { useState, useEffect, useCallback } from 'react'
import { analyticsService, TrendsParams } from '@/services/analytics'
import type { DashboardMetrics, TrendDataPoint, CostBreakdown } from '@/types'

export function useDashboardMetrics() {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetch = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const result = await analyticsService.getDashboard()
      setMetrics(result)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load metrics')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetch()
  }, [fetch])

  return { metrics, loading, error, refetch: fetch }
}

export function useTrends(params?: TrendsParams) {
  const [trends, setTrends] = useState<TrendDataPoint[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setLoading(true)
    analyticsService
      .getTrends(params)
      .then(setTrends)
      .catch((err) =>
        setError(err instanceof Error ? err.message : 'Failed to load trends'),
      )
      .finally(() => setLoading(false))
  }, [JSON.stringify(params)]) // eslint-disable-line react-hooks/exhaustive-deps

  return { trends, loading, error }
}

export function useCosts(params?: { period?: '7d' | '30d' | '90d' }) {
  const [costs, setCosts] = useState<CostBreakdown | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setLoading(true)
    analyticsService
      .getCosts(params)
      .then(setCosts)
      .catch((err) =>
        setError(err instanceof Error ? err.message : 'Failed to load costs'),
      )
      .finally(() => setLoading(false))
  }, [JSON.stringify(params)]) // eslint-disable-line react-hooks/exhaustive-deps

  return { costs, loading, error }
}
