import Link from 'next/link'
import { Video as VideoIcon, Clock, ArrowRight } from 'lucide-react'
import { Card } from '@/components/ui/Card'
import { DecisionBadge } from '@/components/moderation/DecisionBadge'
import { STATUS_COLORS, STATUS_LABELS } from '@/lib/constants'
import { cn, formatRelative, formatDuration } from '@/lib/utils'
import type { VideoListItem } from '@/types'

interface VideoCardProps {
  video: VideoListItem
}

function VideoCard({ video }: VideoCardProps) {
  return (
    <Card className="hover:border-brand/30 transition-colors">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3 flex-1 min-w-0">
          <div className="w-10 h-10 rounded-lg bg-gray-100 flex items-center justify-center shrink-0">
            <VideoIcon className="w-5 h-5 text-text-muted" />
          </div>
          <div className="flex-1 min-w-0">
            <p className="font-semibold text-text-primary truncate">{video.title}</p>
            <div className="flex items-center gap-2 mt-1">
              <span
                className={cn(
                  'inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border',
                  STATUS_COLORS[video.status],
                )}
              >
                {STATUS_LABELS[video.status]}
              </span>
              {video.duration_seconds != null && (
                <span className="text-xs text-text-muted flex items-center gap-1">
                  <Clock className="w-3 h-3" />
                  {formatDuration(video.duration_seconds)}
                </span>
              )}
            </div>
          </div>
        </div>
        {video.decision && <DecisionBadge decision={video.decision} />}
      </div>
      <div className="flex items-center justify-between mt-3">
        <span className="text-xs text-text-muted">
          {formatRelative(video.submitted_at)}
        </span>
        <Link
          href={`/videos/${video.id}`}
          className="flex items-center gap-1 text-xs font-semibold text-brand hover:text-brand-hover transition-colors"
        >
          View <ArrowRight className="w-3 h-3" />
        </Link>
      </div>
    </Card>
  )
}

export { VideoCard }
