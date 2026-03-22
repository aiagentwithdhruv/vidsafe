import Link from 'next/link'
import { Clock, ArrowRight } from 'lucide-react'
import { Card } from '@/components/ui/Card'
import { SeverityBadge } from '@/components/moderation/SeverityBadge'
import { CategoryTagList } from '@/components/moderation/CategoryTag'
import { ConfidenceBar } from '@/components/moderation/ConfidenceBar'
import { formatRelative, formatDuration } from '@/lib/utils'
import type { ReviewItem } from '@/types'

interface ReviewCardProps {
  item: ReviewItem
}

function ReviewCard({ item }: ReviewCardProps) {
  return (
    <Card className="hover:border-brand/30 transition-colors">
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1 min-w-0">
          <p className="font-semibold text-text-primary truncate">{item.video.title}</p>
          <div className="flex items-center gap-3 mt-1">
            <SeverityBadge severity={item.severity} />
            <span className="text-xs text-text-muted flex items-center gap-1">
              <Clock className="w-3 h-3" />
              {item.video.duration_seconds != null
                ? formatDuration(item.video.duration_seconds)
                : '—'}
            </span>
          </div>
        </div>
        <Link
          href={`/reviews/${item.id}`}
          className="flex items-center gap-1 text-xs font-semibold text-brand hover:text-brand-hover transition-colors shrink-0"
        >
          Review <ArrowRight className="w-3 h-3" />
        </Link>
      </div>

      <div className="mt-3">
        <CategoryTagList categories={item.categories} max={3} />
      </div>

      {item.fusion_result && (
        <div className="mt-3">
          <ConfidenceBar
            value={item.fusion_result.confidence}
            label="AI Confidence"
            size="sm"
          />
        </div>
      )}

      <p className="mt-3 text-xs text-text-muted">
        Queued {formatRelative(item.created_at)}
      </p>
    </Card>
  )
}

export { ReviewCard }
