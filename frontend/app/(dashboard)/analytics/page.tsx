'use client'

import { useState } from 'react'
import { Header } from '@/components/layout/Header'
import { MetricCard } from '@/components/analytics/MetricCard'
import { CategoryChart } from '@/components/analytics/CategoryChart'
import { TrendChart } from '@/components/analytics/TrendChart'
import { CostBreakdownCard } from '@/components/analytics/CostBreakdown'
import { SkeletonCard } from '@/components/ui/Skeleton'
import { Select } from '@/components/ui/Select'
import { useDashboardMetrics, useTrends, useCosts } from '@/hooks/useAnalytics'
import { formatNumber, formatCurrency } from '@/lib/utils'
import { Video, ShieldCheck, AlertTriangle, DollarSign } from 'lucide-react'

const PERIOD_OPTIONS = [
  { value: '7d', label: 'Last 7 days' },
  { value: '30d', label: 'Last 30 days' },
  { value: '90d', label: 'Last 90 days' },
]

export default function AnalyticsPage() {
  const [period, setPeriod] = useState<'7d' | '30d' | '90d'>('7d')
  const { metrics, loading } = useDashboardMetrics()
  const { trends } = useTrends({ period })
  const { costs } = useCosts({ period })

  return (
    <div className="flex flex-col flex-1">
      <Header
        title="Analytics"
        description="Platform usage and cost insights"
        action={
          <div className="w-40">
            <Select
              options={PERIOD_OPTIONS}
              value={period}
              onChange={(e) => setPeriod(e.target.value as '7d' | '30d' | '90d')}
            />
          </div>
        }
      />

      <div className="flex-1 p-6 space-y-6">
        {/* Key Metrics */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {loading ? (
            Array.from({ length: 4 }).map((_, i) => <SkeletonCard key={i} />)
          ) : (
            <>
              <MetricCard
                label="Videos Processed"
                value={formatNumber(metrics?.total_videos_today)}
                delta={metrics?.total_videos_today_delta}
                icon={Video}
              />
              <MetricCard
                label="Auto-Moderation Rate"
                value={`${metrics?.auto_moderated_rate?.toFixed(1) ?? '—'}%`}
                icon={ShieldCheck}
              />
              <MetricCard
                label="Pending Reviews"
                value={formatNumber(metrics?.pending_reviews)}
                delta={metrics?.pending_reviews_delta}
                invertDelta
                icon={AlertTriangle}
              />
              <MetricCard
                label="AI Cost"
                value={formatCurrency(metrics?.ai_cost_today_usd, 'USD', 4)}
                delta={metrics?.ai_cost_today_delta}
                invertDelta
                icon={DollarSign}
              />
            </>
          )}
        </div>

        {/* Trend Chart */}
        <TrendChart data={trends} />

        {/* Category + Cost */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {metrics?.top_categories ? (
            <CategoryChart data={metrics.top_categories} />
          ) : (
            <SkeletonCard />
          )}
          <CostBreakdownCard data={costs} />
        </div>

        {/* Decision Breakdown */}
        {metrics?.decisions_by_type && (
          <div className="bg-surface border border-border rounded-lg p-5">
            <h3 className="text-base font-semibold text-text-primary mb-4">
              Decision Breakdown
            </h3>
            <div className="grid grid-cols-4 gap-4">
              {(
                Object.entries(metrics.decisions_by_type) as [string, number][]
              ).map(([decision, count]) => (
                <div key={decision} className="text-center">
                  <p className="text-2xl font-bold text-text-primary">
                    {formatNumber(count)}
                  </p>
                  <p className="text-xs text-text-muted capitalize mt-1">{decision}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
