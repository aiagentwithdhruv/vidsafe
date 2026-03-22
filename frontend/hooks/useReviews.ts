'use client'

import { useState, useEffect, useCallback } from 'react'
import { reviewsService, ReviewListParams } from '@/services/reviews'
import type { ReviewItem, ReviewDecisionPayload, PaginatedResponse } from '@/types'

export function useReviewList(params?: ReviewListParams) {
  const [data, setData] = useState<PaginatedResponse<ReviewItem> | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetch = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const result = await reviewsService.list(params)
      setData(result)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load reviews')
    } finally {
      setLoading(false)
    }
  }, [JSON.stringify(params)]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    fetch()
  }, [fetch])

  return { data, loading, error, refetch: fetch }
}

export function useReview(id: string) {
  const [review, setReview] = useState<ReviewItem | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [deciding, setDeciding] = useState(false)

  const fetch = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const result = await reviewsService.get(id)
      setReview(result)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load review')
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => {
    if (id) fetch()
  }, [fetch, id])

  const decide = useCallback(
    async (payload: ReviewDecisionPayload) => {
      setDeciding(true)
      try {
        await reviewsService.decide(id, payload)
        await fetch()
      } finally {
        setDeciding(false)
      }
    },
    [id, fetch],
  )

  return { review, loading, error, deciding, decide, refetch: fetch }
}
