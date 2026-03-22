import { cn } from '@/lib/utils'
import { SEVERITY_COLORS, SEVERITY_LABELS } from '@/lib/constants'
import type { SeverityLevel } from '@/types'

interface SeverityBadgeProps {
  severity: SeverityLevel
  dot?: boolean
  className?: string
}

function SeverityBadge({ severity, dot = true, className }: SeverityBadgeProps) {
  const colorClass = SEVERITY_COLORS[severity]
  const label = SEVERITY_LABELS[severity]

  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border',
        colorClass,
        className,
      )}
    >
      {dot && <span className="w-1.5 h-1.5 rounded-full bg-current opacity-70 shrink-0" />}
      {label}
    </span>
  )
}

export { SeverityBadge }
