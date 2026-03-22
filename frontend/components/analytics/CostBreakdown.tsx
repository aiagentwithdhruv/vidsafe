'use client'

import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'
import { Card } from '@/components/ui/Card'
import { formatCurrency, formatDate } from '@/lib/utils'
import type { CostBreakdown } from '@/types'

interface CostBreakdownProps {
  data: CostBreakdown | null
  className?: string
}

function CostBreakdownCard({ data, className }: CostBreakdownProps) {
  if (!data) {
    return (
      <Card title="AI Cost Breakdown" className={className}>
        <p className="text-sm text-text-muted py-4">No cost data available</p>
      </Card>
    )
  }

  const chartData = data.breakdown_by_day.map((d) => ({
    date: formatDate(d.date, 'MMM d'),
    cost: d.cost_usd,
  }))

  const services = [
    { label: 'OpenAI Whisper', value: data.whisper_usd, color: 'bg-brand' },
    { label: 'Anthropic Haiku', value: data.haiku_usd, color: 'bg-purple-500' },
    { label: 'YOLO v8', value: data.yolo_usd, color: 'bg-orange-500' },
  ]

  return (
    <Card title="AI Cost Breakdown" className={className}>
      <div className="grid grid-cols-3 gap-3 mb-4">
        {services.map((s) => (
          <div key={s.label} className="bg-gray-50 rounded-lg p-3">
            <div className="flex items-center gap-2 mb-1">
              <span className={`w-2 h-2 rounded-full ${s.color}`} />
              <span className="text-xs text-text-muted">{s.label}</span>
            </div>
            <p className="text-sm font-semibold text-text-primary">
              {formatCurrency(s.value, 'USD', 4)}
            </p>
          </div>
        ))}
      </div>

      {chartData.length > 0 && (
        <ResponsiveContainer width="100%" height={160}>
          <AreaChart data={chartData} margin={{ top: 4, right: 4, left: -28, bottom: 0 }}>
            <defs>
              <linearGradient id="costGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#0A66C2" stopOpacity={0.15} />
                <stop offset="95%" stopColor="#0A66C2" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" vertical={false} />
            <XAxis
              dataKey="date"
              tick={{ fontSize: 10, fill: '#6B7280' }}
              tickLine={false}
              axisLine={false}
            />
            <YAxis
              tick={{ fontSize: 10, fill: '#6B7280' }}
              tickLine={false}
              axisLine={false}
              tickFormatter={(v) => `$${v.toFixed(2)}`}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: '#FFFFFF',
                border: '1px solid #E5E7EB',
                borderRadius: '8px',
                fontSize: 11,
              }}
              formatter={(v: number) => [`$${v.toFixed(4)}`, 'AI Cost']}
            />
            <Area
              type="monotone"
              dataKey="cost"
              stroke="#0A66C2"
              strokeWidth={2}
              fill="url(#costGradient)"
              dot={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      )}
    </Card>
  )
}

export { CostBreakdownCard }
