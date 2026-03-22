'use client'

import {
  Video,
  Shield,
  AlertTriangle,
  Clock,
  DollarSign,
  CheckCircle,
} from 'lucide-react'
import { Header } from '@/components/layout/Header'
import { MetricCard } from '@/components/analytics/MetricCard'
import { CategoryChart } from '@/components/analytics/CategoryChart'
import { TrendChart } from '@/components/analytics/TrendChart'
import { SkeletonCard } from '@/components/ui/Skeleton'
import { useDashboardMetrics, useTrends } from '@/hooks/useAnalytics'
import { formatNumber, formatCurrency, formatProcessingTime } from '@/lib/utils'

export default function DashboardPage() {
  const { metrics, loading, error } = useDashboardMetrics()
  const { trends } = useTrends({ period: '7d' })

  return (
    <div className="flex flex-col flex-1">
      <Header title="Dashboard" description="Platform overview for today" />

      <div className="flex-1 p-6 space-y-6">
        {error && (
          <div className="p-3 rounded-lg bg-red-50 border border-red-200">
            <p className="text-sm text-error">{error}</p>
          </div>
        )}

        {/* Metric Grid */}
        <div className="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
          {loading ? (
            Array.from({ length: 6 }).map((_, i) => (
              <SkeletonCard key={i} />
            ))
          ) : (
            <>
              <MetricCard
                label="Videos Today"
                value={formatNumber(metrics?.total_videos_today)}
                delta={metrics?.total_videos_today_delta}
                icon={Video}
              />
              <MetricCard
                label="Auto-Moderated"
                value={`${metrics?.auto_moderated_rate?.toFixed(1) ?? '—'}%`}
                icon={Shield}
              />
              <MetricCard
                label="Pending Reviews"
                value={formatNumber(metrics?.pending_reviews)}
                delta={metrics?.pending_reviews_delta}
                invertDelta
                icon={AlertTriangle}
              />
              <MetricCard
                label="Avg Processing"
                value={formatProcessingTime(metrics?.avg_processing_time_ms)}
                delta={metrics?.avg_processing_time_delta}
                invertDelta
                icon={Clock}
              />
              <MetricCard
                label="AI Cost Today"
                value={formatCurrency(metrics?.ai_cost_today_usd, 'USD', 4)}
                delta={metrics?.ai_cost_today_delta}
                invertDelta
                icon={DollarSign}
              />
              <MetricCard
                label="Approved"
                value={formatNumber(metrics?.decisions_by_type?.approve)}
                icon={CheckCircle}
              />
            </>
          )}
        </div>

        {/* Charts */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {metrics?.top_categories ? (
            <CategoryChart data={metrics.top_categories} />
          ) : (
            <SkeletonCard />
          )}
          {trends.length > 0 ? (
            <TrendChart data={trends} />
          ) : (
            <SkeletonCard />
          )}
        </div>
      </div>
    </div>
  )
}
