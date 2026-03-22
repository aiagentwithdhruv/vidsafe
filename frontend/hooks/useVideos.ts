'use client'

import { useState, useEffect, useCallback } from 'react'
import { videosService, VideoListParams } from '@/services/videos'
import type { Video, VideoListItem, PaginatedResponse } from '@/types'

export function useVideoList(params?: VideoListParams) {
  const [data, setData] = useState<PaginatedResponse<VideoListItem> | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetch = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const result = await videosService.list(params)
      setData(result)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load videos')
    } finally {
      setLoading(false)
    }
  }, [JSON.stringify(params)]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    fetch()
  }, [fetch])

  return { data, loading, error, refetch: fetch }
}

export function useVideo(id: string) {
  const [video, setVideo] = useState<Video | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetch = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const result = await videosService.get(id)
      setVideo(result)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load video')
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => {
    if (id) fetch()
  }, [fetch, id])

  return { video, loading, error, refetch: fetch }
}

export function useVideoResults(id: string) {
  const [results, setResults] = useState<Awaited<ReturnType<typeof videosService.getResults>> | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!id) {
      setLoading(false)
      return
    }
    setLoading(true)
    videosService
      .getResults(id)
      .then(setResults)
      .catch((err) =>
        setError(err instanceof Error ? err.message : 'Failed to load results'),
      )
      .finally(() => setLoading(false))
  }, [id])

  return { results, loading, error }
}
