import { cn } from '@/lib/utils'

interface ConfidenceBarProps {
  value: number
  label?: string
  showLabel?: boolean
  size?: 'sm' | 'md'
  className?: string
}

function getBarColor(value: number): string {
  if (value >= 0.85) return 'bg-error'
  if (value >= 0.65) return 'bg-warning'
  if (value >= 0.4) return 'bg-yellow-400'
  return 'bg-success'
}

function ConfidenceBar({
  value,
  label,
  showLabel = true,
  size = 'md',
  className,
}: ConfidenceBarProps) {
  const percent = Math.min(100, Math.max(0, Math.round(value * 100)))
  const barColor = getBarColor(value)

  return (
    <div className={cn('w-full', className)}>
      {(label || showLabel) && (
        <div className="flex items-center justify-between mb-1">
          {label && <span className="text-xs text-text-muted">{label}</span>}
          {showLabel && (
            <span className="text-xs font-medium text-text-primary">{percent}%</span>
          )}
        </div>
      )}
      <div
        className={cn(
          'w-full rounded-full bg-gray-100 overflow-hidden',
          size === 'sm' ? 'h-1.5' : 'h-2',
        )}
      >
        <div
          className={cn('h-full rounded-full transition-all duration-300', barColor)}
          style={{ width: `${percent}%` }}
        />
      </div>
    </div>
  )
}

export { ConfidenceBar }
