'use client'

import { Bell } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useAuth } from '@/hooks/useAuth'

interface HeaderProps {
  title: string
  description?: string
  action?: React.ReactNode
  className?: string
}

function Header({ title, description, action, className }: HeaderProps) {
  const { user } = useAuth()

  return (
    <header
      className={cn(
        'h-14 flex items-center justify-between gap-4 px-6',
        'bg-surface border-b border-border shrink-0',
        className,
      )}
    >
      <div className="min-w-0">
        <h1 className="text-base font-semibold text-text-primary truncate">{title}</h1>
        {description && (
          <p className="text-xs text-text-muted">{description}</p>
        )}
      </div>

      <div className="flex items-center gap-3 shrink-0">
        {action}
        <button className="p-1.5 rounded-lg hover:bg-gray-100 text-text-muted transition-colors relative">
          <Bell className="w-4 h-4" />
          <span className="absolute top-1 right-1 w-1.5 h-1.5 bg-error rounded-full" />
        </button>
        {user && (
          <div className="w-7 h-7 rounded-full bg-brand flex items-center justify-center">
            <span className="text-xs font-bold text-white">
              {user.full_name.charAt(0).toUpperCase()}
            </span>
          </div>
        )}
      </div>
    </header>
  )
}

export { Header }
