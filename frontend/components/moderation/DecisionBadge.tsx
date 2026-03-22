import { cn } from '@/lib/utils'
import { DECISION_COLORS, DECISION_LABELS } from '@/lib/constants'
import type { ModerationDecision } from '@/types'
import { CheckCircle, Flag, MinusCircle, XCircle } from 'lucide-react'

interface DecisionBadgeProps {
  decision: ModerationDecision
  showIcon?: boolean
  className?: string
}

const DECISION_ICONS: Record<ModerationDecision, React.ElementType> = {
  approve: CheckCircle,
  flag: Flag,
  restrict: MinusCircle,
  remove: XCircle,
}

function DecisionBadge({ decision, showIcon = true, className }: DecisionBadgeProps) {
  const colorClass = DECISION_COLORS[decision]
  const label = DECISION_LABELS[decision]
  const Icon = DECISION_ICONS[decision]

  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border',
        colorClass,
        className,
      )}
    >
      {showIcon && <Icon className="w-3 h-3 shrink-0" />}
      {label}
    </span>
  )
}

export { DecisionBadge }
