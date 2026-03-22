'use client'

import { useParams, useRouter } from 'next/navigation'
import { ArrowLeft } from 'lucide-react'
import { Header } from '@/components/layout/Header'
import { VideoDetail } from '@/components/videos/VideoDetail'
import { SkeletonCard } from '@/components/ui/Skeleton'
import { useVideo, useVideoResults } from '@/hooks/useVideos'

export default function VideoDetailPage() {
  const { id } = useParams<{ id: string }>()
  const router = useRouter()
  const { video, loading: videoLoading, error: videoError } = useVideo(id)
  const { results, loading: resultsLoading } = useVideoResults(id)

  const loading = videoLoading || resultsLoading

  if (loading) {
    return (
      <div className="flex flex-col flex-1">
        <Header title="Loading video..." />
        <div className="p-6 space-y-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
      </div>
    )
  }

  if (videoError || !video) {
    return (
      <div className="flex flex-col flex-1">
        <Header title="Video not found" />
        <div className="p-6">
          <p className="text-sm text-error">{videoError ?? 'Video not found'}</p>
        </div>
      </div>
    )
  }

  return (
    <div className="flex flex-col flex-1">
      <Header title={video.title} description={`ID: ${video.id.slice(0, 8)}...`} />

      <div className="flex-1 p-6 space-y-5">
        <button
          onClick={() => router.back()}
          className="flex items-center gap-2 text-sm text-text-muted hover:text-text-primary transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to videos
        </button>

        <VideoDetail
          video={video}
          visual={results?.visual ?? null}
          audio={results?.audio ?? null}
          fusion={results?.fusion ?? null}
          decision={results?.decision ?? null}
        />
      </div>
    </div>
  )
}
