import type { ModerationDecision, SeverityLevel, VideoStatus } from '@/types'

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://localhost:8000/api/v1'

export const APP_NAME = process.env.NEXT_PUBLIC_APP_NAME ?? 'VidSafe'

// ─── Token Storage ─────────────────────────────────────────────────────────────

export const TOKEN_KEY = 'vidsafe_access_token'

// ─── Decision Colors ───────────────────────────────────────────────────────────

export const DECISION_COLORS: Record<ModerationDecision, string> = {
  approve: 'text-success bg-green-50 border-green-200',
  flag: 'text-warning bg-amber-50 border-amber-200',
  restrict: 'text-orange-700 bg-orange-50 border-orange-200',
  remove: 'text-error bg-red-50 border-red-200',
}

export const DECISION_LABELS: Record<ModerationDecision, string> = {
  approve: 'Approved',
  flag: 'Flagged',
  restrict: 'Restricted',
  remove: 'Removed',
}

// ─── Severity Colors ───────────────────────────────────────────────────────────

export const SEVERITY_COLORS: Record<SeverityLevel, string> = {
  low: 'text-success bg-green-50 border-green-200',
  medium: 'text-warning bg-amber-50 border-amber-200',
  high: 'text-orange-700 bg-orange-50 border-orange-200',
  critical: 'text-error bg-red-50 border-red-200',
}

export const SEVERITY_LABELS: Record<SeverityLevel, string> = {
  low: 'Low',
  medium: 'Medium',
  high: 'High',
  critical: 'Critical',
}

// ─── Status Colors ─────────────────────────────────────────────────────────────

export const STATUS_COLORS: Record<VideoStatus, string> = {
  pending: 'text-text-muted bg-gray-50 border-gray-200',
  ingesting: 'text-brand bg-blue-50 border-blue-200',
  analyzing_visual: 'text-brand bg-blue-50 border-blue-200',
  analyzing_audio: 'text-brand bg-blue-50 border-blue-200',
  fusing: 'text-brand bg-blue-50 border-blue-200',
  completed: 'text-success bg-green-50 border-green-200',
  failed: 'text-error bg-red-50 border-red-200',
}

export const STATUS_LABELS: Record<VideoStatus, string> = {
  pending: 'Pending',
  ingesting: 'Ingesting',
  analyzing_visual: 'Analyzing Visual',
  analyzing_audio: 'Analyzing Audio',
  fusing: 'Fusing Signals',
  completed: 'Completed',
  failed: 'Failed',
}

// ─── Category Colors ───────────────────────────────────────────────────────────

export const CATEGORY_COLORS: Record<string, string> = {
  nudity: 'text-pink-700 bg-pink-50 border-pink-200',
  violence: 'text-red-700 bg-red-50 border-red-200',
  weapons: 'text-orange-700 bg-orange-50 border-orange-200',
  hate_speech: 'text-purple-700 bg-purple-50 border-purple-200',
  toxicity: 'text-yellow-700 bg-yellow-50 border-yellow-200',
  profanity: 'text-amber-700 bg-amber-50 border-amber-200',
  spam: 'text-gray-700 bg-gray-50 border-gray-200',
  other: 'text-text-muted bg-gray-50 border-gray-200',
}

export const CHART_COLORS = {
  approve: '#057642',
  flag: '#B45309',
  restrict: '#EA580C',
  remove: '#B91C1C',
  brand: '#0A66C2',
  muted: '#E5E7EB',
}

// ─── Nav Items ─────────────────────────────────────────────────────────────────

export const NAV_ITEMS = [
  { href: '/dashboard', label: 'Dashboard', icon: 'LayoutDashboard' },
  { href: '/reviews', label: 'Reviews', icon: 'ClipboardList' },
  { href: '/videos', label: 'Videos', icon: 'Video' },
  { href: '/analytics', label: 'Analytics', icon: 'BarChart3' },
  { href: '/policies', label: 'Policies', icon: 'ShieldCheck' },
  { href: '/settings', label: 'Settings', icon: 'Settings' },
] as const

export const PAGINATION_DEFAULT_PAGE_SIZE = 20
