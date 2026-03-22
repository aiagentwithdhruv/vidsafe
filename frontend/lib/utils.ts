import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'
import { format, formatDistanceToNow, parseISO } from 'date-fns'

// ─── Tailwind Class Merger ─────────────────────────────────────────────────────

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

// ─── Date Formatting ───────────────────────────────────────────────────────────

export function formatDate(dateString: string, pattern = 'MMM d, yyyy') {
  try {
    return format(parseISO(dateString), pattern)
  } catch {
    return dateString
  }
}

export function formatDateTime(dateString: string) {
  try {
    return format(parseISO(dateString), 'MMM d, yyyy h:mm a')
  } catch {
    return dateString
  }
}

export function formatRelative(dateString: string) {
  try {
    return formatDistanceToNow(parseISO(dateString), { addSuffix: true })
  } catch {
    return dateString
  }
}

// ─── Duration Formatting ───────────────────────────────────────────────────────

export function formatDuration(seconds: number | null | undefined): string {
  if (seconds == null) return '—'
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = Math.floor(seconds % 60)
  if (h > 0) {
    return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
  }
  return `${m}:${String(s).padStart(2, '0')}`
}

export function formatProcessingTime(ms: number | null | undefined): string {
  if (ms == null) return '—'
  if (ms < 1000) return `${ms}ms`
  if (ms < 60_000) return `${(ms / 1000).toFixed(1)}s`
  return `${(ms / 60_000).toFixed(1)}m`
}

// ─── File Size Formatting ──────────────────────────────────────────────────────

export function formatFileSize(bytes: number | null | undefined): string {
  if (bytes == null) return '—'
  const units = ['B', 'KB', 'MB', 'GB']
  let size = bytes
  let unit = 0
  while (size >= 1024 && unit < units.length - 1) {
    size /= 1024
    unit++
  }
  return `${size.toFixed(1)} ${units[unit]}`
}

// ─── Currency Formatting ───────────────────────────────────────────────────────

export function formatCurrency(
  amount: number | null | undefined,
  currency = 'USD',
  decimals = 4,
): string {
  if (amount == null) return '—'
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    minimumFractionDigits: decimals > 2 ? 0 : decimals,
    maximumFractionDigits: decimals,
  }).format(amount)
}

// ─── Number Formatting ─────────────────────────────────────────────────────────

export function formatNumber(n: number | null | undefined): string {
  if (n == null) return '—'
  return new Intl.NumberFormat('en-US').format(n)
}

export function formatPercent(
  value: number | null | undefined,
  decimals = 1,
): string {
  if (value == null) return '—'
  return `${(value * 100).toFixed(decimals)}%`
}

// ─── Score Formatting ──────────────────────────────────────────────────────────

export function formatScore(score: number): string {
  return `${(score * 100).toFixed(0)}%`
}

export function scoreToPercent(score: number): number {
  return Math.round(score * 100)
}

// ─── Delta Formatting ─────────────────────────────────────────────────────────

export function formatDelta(delta: number): string {
  const sign = delta > 0 ? '+' : ''
  return `${sign}${delta.toFixed(1)}%`
}

export function deltaColor(delta: number, invertPositive = false): string {
  const isGood = invertPositive ? delta < 0 : delta > 0
  if (delta === 0) return 'text-text-muted'
  return isGood ? 'text-success' : 'text-error'
}

// ─── String Helpers ────────────────────────────────────────────────────────────

export function truncate(str: string, maxLen: number): string {
  if (str.length <= maxLen) return str
  return `${str.slice(0, maxLen - 3)}...`
}

export function capitalizeFirst(str: string): string {
  return str.charAt(0).toUpperCase() + str.slice(1)
}

export function slugToLabel(slug: string): string {
  return slug.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}
