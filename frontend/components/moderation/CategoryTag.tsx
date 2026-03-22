import { Badge } from '@/components/ui/Badge'
import { CATEGORY_COLORS } from '@/lib/constants'
import { slugToLabel } from '@/lib/utils'
import { cn } from '@/lib/utils'

interface CategoryTagProps {
  category: string
  className?: string
}

function CategoryTag({ category, className }: CategoryTagProps) {
  const colorClass = CATEGORY_COLORS[category.toLowerCase()] ?? CATEGORY_COLORS.other

  return (
    <span
      className={cn(
        'inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border',
        colorClass,
        className,
      )}
    >
      {slugToLabel(category)}
    </span>
  )
}

interface CategoryTagListProps {
  categories: string[]
  max?: number
  className?: string
}

function CategoryTagList({ categories, max = 3, className }: CategoryTagListProps) {
  const visible = categories.slice(0, max)
  const overflow = categories.length - max

  return (
    <div className={cn('flex flex-wrap gap-1', className)}>
      {visible.map((cat) => (
        <CategoryTag key={cat} category={cat} />
      ))}
      {overflow > 0 && (
        <Badge variant="default">+{overflow}</Badge>
      )}
    </div>
  )
}

export { CategoryTag, CategoryTagList }
