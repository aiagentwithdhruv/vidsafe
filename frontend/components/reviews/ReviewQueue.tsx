'use client'

import Link from 'next/link'
import { AlertTriangle, Clock } from 'lucide-react'
import { SeverityBadge } from '@/components/moderation/SeverityBadge'
import { CategoryTagList } from '@/components/moderation/CategoryTag'
import { ConfidenceBar } from '@/components/moderation/ConfidenceBar'
import { SkeletonTable } from '@/components/ui/Skeleton'
import { EmptyState } from '@/components/ui/EmptyState'
import { formatRelative, formatDuration } from '@/lib/utils'
import type { ReviewItem } from '@/types'

interface ReviewQueueProps {
  items: ReviewItem[]
  loading: boolean
  error: string | null
}

function ReviewQueue({ items, loading, error }: ReviewQueueProps) {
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
        icon={AlertTriangle}
        title="No reviews pending"
        description="All videos have been moderated. New flagged content will appear here."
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
                Severity
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold text-text-muted uppercase tracking-wider">
                Categories
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold text-text-muted uppercase tracking-wider w-32">
                Confidence
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold text-text-muted uppercase tracking-wider">
                Queued
              </th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {items.map((item) => (
              <tr key={item.id} className="hover:bg-gray-50 transition-colors">
                <td className="px-4 py-3">
                  <div>
                    <p className="font-medium text-text-primary truncate max-w-[200px]">
                      {item.video.title}
                    </p>
                    <p className="text-xs text-text-muted flex items-center gap-1 mt-0.5">
                      <Clock className="w-3 h-3" />
                      {item.video.duration_seconds != null
                        ? formatDuration(item.video.duration_seconds)
                        : '—'}
                    </p>
                  </div>
                </td>
                <td className="px-4 py-3">
                  <SeverityBadge severity={item.severity} />
                </td>
                <td className="px-4 py-3">
                  <CategoryTagList categories={item.categories} max={2} />
                </td>
                <td className="px-4 py-3 w-36">
                  {item.fusion_result ? (
                    <ConfidenceBar
                      value={item.fusion_result.confidence}
                      size="sm"
                    />
                  ) : (
                    <span className="text-xs text-text-muted">—</span>
                  )}
                </td>
                <td className="px-4 py-3 text-xs text-text-muted whitespace-nowrap">
                  {formatRelative(item.created_at)}
                </td>
                <td className="px-4 py-3 text-right">
                  <Link
                    href={`/reviews/${item.id}`}
                    className="text-xs font-semibold text-brand hover:text-brand-hover transition-colors"
                  >
                    Review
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

export { ReviewQueue }
