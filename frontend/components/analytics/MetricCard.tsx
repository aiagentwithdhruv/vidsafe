import { cn, formatDelta, deltaColor } from '@/lib/utils'
import type { LucideIcon } from 'lucide-react'
import { TrendingUp, TrendingDown, Minus } from 'lucide-react'

interface MetricCardProps {
  label: string
  value: string | number
  delta?: number
  invertDelta?: boolean
  icon?: LucideIcon
  className?: string
}

function MetricCard({
  label,
  value,
  delta,
  invertDelta = false,
  icon: Icon,
  className,
}: MetricCardProps) {
  const deltaClass = delta != null ? deltaColor(delta, invertDelta) : ''
  const TrendIcon =
    delta == null || delta === 0 ? Minus : delta > 0 ? TrendingUp : TrendingDown

  return (
    <div
      className={cn(
        'bg-surface border border-border rounded-lg p-5',
        className,
      )}
    >
      <div className="flex items-start justify-between">
        <div className="flex-1 min-w-0">
          <p className="text-xs font-medium text-text-muted uppercase tracking-wider">
            {label}
          </p>
          <p className="mt-1.5 text-2xl font-bold text-text-primary">{value}</p>
          {delta != null && (
            <div className={cn('flex items-center gap-1 mt-1', deltaClass)}>
              <TrendIcon className="w-3.5 h-3.5" />
              <span className="text-xs font-medium">{formatDelta(delta)} vs yesterday</span>
            </div>
          )}
        </div>
        {Icon && (
          <div className="w-10 h-10 rounded-lg bg-brand/10 flex items-center justify-center shrink-0">
            <Icon className="w-5 h-5 text-brand" />
          </div>
        )}
      </div>
    </div>
  )
}

export { MetricCard }
