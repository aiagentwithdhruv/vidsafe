'use client'

import { useState } from 'react'
import { useParams, useRouter } from 'next/navigation'
import {
  ArrowLeft,
  CheckCircle,
  Flag,
  MinusCircle,
  XCircle,
} from 'lucide-react'
import { Header } from '@/components/layout/Header'
import { Card } from '@/components/ui/Card'
import { Button } from '@/components/ui/Button'
import { Textarea } from '@/components/ui/Input'
import { SeverityBadge } from '@/components/moderation/SeverityBadge'
import { CategoryTagList } from '@/components/moderation/CategoryTag'
import { ConfidenceBar } from '@/components/moderation/ConfidenceBar'
import { EvidenceViewer } from '@/components/reviews/EvidenceViewer'
import { SkeletonCard } from '@/components/ui/Skeleton'
import { useReview } from '@/hooks/useReviews'
import { useVideoResults } from '@/hooks/useVideos'
import { formatRelative } from '@/lib/utils'
import type { ModerationDecision } from '@/types'

const DECISIONS: {
  value: ModerationDecision
  label: string
  icon: React.ElementType
  variant: 'primary' | 'secondary' | 'danger'
  className?: string
}[] = [
  { value: 'approve', label: 'Approve', icon: CheckCircle, variant: 'secondary', className: 'text-success border-success hover:bg-success hover:text-white' },
  { value: 'flag', label: 'Flag', icon: Flag, variant: 'secondary', className: 'text-warning border-warning hover:bg-warning hover:text-white' },
  { value: 'restrict', label: 'Restrict', icon: MinusCircle, variant: 'secondary', className: 'text-orange-600 border-orange-400 hover:bg-orange-500 hover:text-white' },
  { value: 'remove', label: 'Remove', icon: XCircle, variant: 'danger' },
]

export default function ReviewDetailPage() {
  const { id } = useParams<{ id: string }>()
  const router = useRouter()
  const { review, loading, error, deciding, decide } = useReview(id)
  const { results } = useVideoResults(review?.video_id ?? '')
  const [notes, setNotes] = useState('')
  const [actionLoading, setActionLoading] = useState<ModerationDecision | null>(null)

  async function handleDecide(decision: ModerationDecision) {
    setActionLoading(decision)
    try {
      await decide({ decision, notes: notes.trim() || undefined })
      router.push('/reviews')
    } finally {
      setActionLoading(null)
    }
  }

  if (loading) {
    return (
      <div className="flex flex-col flex-1">
        <Header title="Loading review..." />
        <div className="p-6 space-y-4">
          {Array.from({ length: 3 }).map((_, i) => <SkeletonCard key={i} />)}
        </div>
      </div>
    )
  }

  if (error || !review) {
    return (
      <div className="flex flex-col flex-1">
        <Header title="Review not found" />
        <div className="p-6">
          <p className="text-sm text-error">{error ?? 'Review not found'}</p>
        </div>
      </div>
    )
  }

  const alreadyDecided = review.status === 'decided'

  return (
    <div className="flex flex-col flex-1">
      <Header
        title={`Review — ${review.video.title}`}
        description={`Queued ${formatRelative(review.created_at)}`}
      />

      <div className="flex-1 p-6 space-y-5">
        <button
          onClick={() => router.back()}
          className="flex items-center gap-2 text-sm text-text-muted hover:text-text-primary transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to queue
        </button>

        {/* Meta */}
        <Card>
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2 className="text-base font-semibold text-text-primary">
                {review.video.title}
              </h2>
              <div className="flex items-center gap-3 mt-2">
                <SeverityBadge severity={review.severity} />
                {alreadyDecided && review.decision && (
                  <span className="text-xs text-text-muted">
                    Decided: <strong className="capitalize">{review.decision}</strong>
                  </span>
                )}
              </div>
            </div>
            {review.fusion_result && (
              <div className="text-right shrink-0">
                <p className="text-xs text-text-muted">AI Confidence</p>
                <p className="text-lg font-bold text-text-primary">
                  {Math.round(review.fusion_result.confidence * 100)}%
                </p>
              </div>
            )}
          </div>

          <div className="mt-4">
            <p className="text-xs text-text-muted mb-2">Detected Categories</p>
            <CategoryTagList categories={review.categories} max={6} />
          </div>

          {review.fusion_result && (
            <div className="mt-4 max-w-xs">
              <ConfidenceBar
                value={review.fusion_result.overall_score}
                label="Overall Score"
                size="sm"
              />
            </div>
          )}
        </Card>

        {/* Evidence */}
        <EvidenceViewer
          visual={results?.visual ?? null}
          audio={results?.audio ?? null}
          fusion={results?.fusion ?? null}
        />

        {/* Decision Panel */}
        {!alreadyDecided && (
          <Card title="Make Decision">
            <div className="mt-4 space-y-4">
              <Textarea
                label="Notes (optional)"
                placeholder="Add context for your decision..."
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                rows={3}
              />
              <div className="flex flex-wrap gap-3">
                {DECISIONS.map(({ value, label, icon: Icon, variant, className }) => (
                  <Button
                    key={value}
                    variant={variant}
                    size="md"
                    className={className}
                    loading={actionLoading === value}
                    disabled={deciding}
                    onClick={() => handleDecide(value)}
                  >
                    <Icon className="w-4 h-4" />
                    {label}
                  </Button>
                ))}
              </div>
            </div>
          </Card>
        )}

        {alreadyDecided && (
          <Card>
            <p className="text-sm text-text-muted text-center py-2">
              This review has already been decided.
            </p>
          </Card>
        )}
      </div>
    </div>
  )
}
