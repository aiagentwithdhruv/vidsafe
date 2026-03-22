'use client'

import Link from 'next/link'
import { Video as VideoIcon } from 'lucide-react'
import { DecisionBadge } from '@/components/moderation/DecisionBadge'
import { Badge } from '@/components/ui/Badge'
import { SkeletonTable } from '@/components/ui/Skeleton'
import { EmptyState } from '@/components/ui/EmptyState'
import { STATUS_LABELS, STATUS_COLORS } from '@/lib/constants'
import { formatRelative, formatDuration, formatFileSize, cn } from '@/lib/utils'
import type { VideoListItem } from '@/types'

interface VideoListProps {
  items: VideoListItem[]
  loading: boolean
  error: string | null
}

function VideoList({ items, loading, error }: VideoListProps) {
  if (loading) return <SkeletonTable rows={8} cols={5} />

  if (error) {
    return (
      <div className="bg-surface border border-border rounded-lg p-8 text-center">
        <p className="text-sm text-error">{error}</p>
      </div>
    )
  }

  if (items.length === 0) {
    return (
      <EmptyState
        icon={VideoIcon}
        title="No videos yet"
        description="Submit a video via the API or upload one to get started."
        className="bg-surface border border-border rounded-lg"
      />
    )
  }

  return (
    <div className="bg-surface border border-border rounded-lg overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border bg-gray-50">
              <th className="px-4 py-3 text-left text-xs font-semibold text-text-muted uppercase tracking-wider">
                Video
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold text-text-muted uppercase tracking-wider">
                Status
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold text-text-muted uppercase tracking-wider">
                Decision
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold text-text-muted uppercase tracking-wider">
                Duration
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold text-text-muted uppercase tracking-wider">
                Submitted
              </th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {items.map((video) => (
              <tr key={video.id} className="hover:bg-gray-50 transition-colors">
                <td className="px-4 py-3">
                  <div className="flex items-center gap-3">
                    <div className="w-9 h-9 rounded-lg bg-gray-100 flex items-center justify-center shrink-0">
                      <VideoIcon className="w-4 h-4 text-text-muted" />
                    </div>
                    <p className="font-medium text-text-primary truncate max-w-[200px]">
                      {video.title}
                    </p>
                  </div>
                </td>
                <td className="px-4 py-3">
                  <span
                    className={cn(
                      'inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border',
                      STATUS_COLORS[video.status],
                    )}
                  >
                    {STATUS_LABELS[video.status]}
                  </span>
                </td>
                <td className="px-4 py-3">
                  {video.decision ? (
                    <DecisionBadge decision={video.decision} />
                  ) : (
                    <span className="text-xs text-text-muted">—</span>
                  )}
                </td>
                <td className="px-4 py-3 text-xs text-text-muted">
                  {formatDuration(video.duration_seconds)}
                </td>
                <td className="px-4 py-3 text-xs text-text-muted whitespace-nowrap">
                  {formatRelative(video.submitted_at)}
                </td>
                <td className="px-4 py-3 text-right">
                  <Link
                    href={`/videos/${video.id}`}
                    className="text-xs font-semibold text-brand hover:text-brand-hover transition-colors"
                  >
                    View
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export { VideoList }
