'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import {
  LayoutDashboard,
  ClipboardList,
  Video,
  BarChart3,
  ShieldCheck,
  Settings,
  Users,
  Key,
  Webhook,
  Bell,
  Shield,
  LogOut,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { useAuth } from '@/hooks/useAuth'

const mainNav = [
  { href: '/', label: 'Dashboard', icon: LayoutDashboard },
  { href: '/reviews', label: 'Reviews', icon: ClipboardList },
  { href: '/videos', label: 'Videos', icon: Video },
  { href: '/analytics', label: 'Analytics', icon: BarChart3 },
  { href: '/policies', label: 'Policies', icon: ShieldCheck },
]

const settingsNav = [
  { href: '/settings', label: 'Settings', icon: Settings },
  { href: '/members', label: 'Members', icon: Users },
  { href: '/api-keys', label: 'API Keys', icon: Key },
  { href: '/webhooks', label: 'Webhooks', icon: Webhook },
  { href: '/alerts', label: 'Alerts', icon: Bell },
]

function NavItem({
  href,
  label,
  icon: Icon,
}: {
  href: string
  label: string
  icon: React.ElementType
}) {
  const pathname = usePathname()
  const isActive =
    href === '/'
      ? pathname === '/'
      : pathname === href || pathname.startsWith(`${href}/`)

  return (
    <Link
      href={href}
      className={cn(
        'flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors',
        isActive
          ? 'bg-brand/10 text-brand'
          : 'text-text-muted hover:bg-gray-100 hover:text-text-primary',
      )}
    >
      <Icon className="w-4 h-4 shrink-0" />
      <span>{label}</span>
    </Link>
  )
}

function Sidebar() {
  const { user, logout } = useAuth()

  return (
    <aside className="w-56 shrink-0 h-screen sticky top-0 flex flex-col bg-surface border-r border-border">
      {/* Logo */}
      <div className="flex items-center gap-2.5 px-4 h-14 border-b border-border">
        <div className="w-7 h-7 rounded-lg bg-brand flex items-center justify-center">
          <Shield className="w-4 h-4 text-white" />
        </div>
        <span className="text-base font-bold text-text-primary">VidSafe</span>
      </div>

      {/* Nav */}
      <nav className="flex-1 overflow-y-auto p-3 space-y-0.5">
        <div className="space-y-0.5">
          {mainNav.map((item) => (
            <NavItem key={item.href} {...item} />
          ))}
        </div>

        <div className="pt-4 mt-4 border-t border-border">
          <p className="px-3 mb-1 text-xs font-semibold text-text-muted uppercase tracking-wider">
            Configuration
          </p>
          <div className="space-y-0.5">
            {settingsNav.map((item) => (
              <NavItem key={item.href} {...item} />
            ))}
          </div>
        </div>
      </nav>

      {/* User */}
      {user && (
        <div className="p-3 border-t border-border">
          <div className="flex items-center gap-3 px-2 py-2">
            <div className="w-7 h-7 rounded-full bg-brand flex items-center justify-center shrink-0">
              <span className="text-xs font-bold text-white">
                {user.full_name.charAt(0).toUpperCase()}
              </span>
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-xs font-semibold text-text-primary truncate">{user.full_name}</p>
              <p className="text-xs text-text-muted truncate capitalize">{user.role}</p>
            </div>
            <button
              onClick={logout}
              className="p-1 rounded hover:bg-gray-100 text-text-muted transition-colors"
              title="Log out"
            >
              <LogOut className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}
    </aside>
  )
}

export { Sidebar }
