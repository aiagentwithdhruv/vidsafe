'use client'

import { useState, useEffect, useCallback } from 'react'
import { policiesService, CreatePolicyPayload } from '@/services/policies'
import type { Policy, PaginatedResponse } from '@/types'

export function usePolicyList() {
  const [data, setData] = useState<PaginatedResponse<Policy> | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetch = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const result = await policiesService.list()
      setData(result)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load policies')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetch()
  }, [fetch])

  return { data, loading, error, refetch: fetch }
}

export function usePolicy(id: string) {
  const [policy, setPolicy] = useState<Policy | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [activating, setActivating] = useState(false)

  const fetch = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const result = await policiesService.get(id)
      setPolicy(result)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load policy')
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => {
    if (id) fetch()
  }, [fetch, id])

  const update = useCallback(
    async (payload: Partial<CreatePolicyPayload>) => {
      setSaving(true)
      try {
        const updated = await policiesService.update(id, payload)
        setPolicy(updated)
      } finally {
        setSaving(false)
      }
    },
    [id],
  )

  const activate = useCallback(async () => {
    setActivating(true)
    try {
      const updated = await policiesService.activate(id)
      setPolicy(updated)
    } finally {
      setActivating(false)
    }
  }, [id])

  return { policy, loading, error, saving, activating, update, activate, refetch: fetch }
}
