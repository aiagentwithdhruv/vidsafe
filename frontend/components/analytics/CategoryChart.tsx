'use client'

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts'
import { Card } from '@/components/ui/Card'
import { slugToLabel } from '@/lib/utils'
import type { CategoryBreakdown } from '@/types'

const BAR_COLORS = [
  '#0A66C2',
  '#B45309',
  '#B91C1C',
  '#7C3AED',
  '#DB2777',
  '#EA580C',
  '#057642',
  '#6B7280',
]

interface CategoryChartProps {
  data: CategoryBreakdown[]
  className?: string
}

function CategoryChart({ data, className }: CategoryChartProps) {
  const chartData = data.map((d) => ({
    name: slugToLabel(d.category),
    count: d.count,
    percentage: d.percentage,
  }))

  return (
    <Card title="Category Breakdown" className={className}>
      {chartData.length > 0 ? (
        <ResponsiveContainer width="100%" height={220}>
          <BarChart data={chartData} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" vertical={false} />
            <XAxis
              dataKey="name"
              tick={{ fontSize: 11, fill: '#6B7280' }}
              tickLine={false}
              axisLine={false}
            />
            <YAxis
              tick={{ fontSize: 11, fill: '#6B7280' }}
              tickLine={false}
              axisLine={false}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: '#FFFFFF',
                border: '1px solid #E5E7EB',
                borderRadius: '8px',
                fontSize: 12,
              }}
              formatter={(value: number) => [value, 'Videos']}
            />
            <Bar dataKey="count" radius={[4, 4, 0, 0]}>
              {chartData.map((_, idx) => (
                <Cell
                  key={idx}
                  fill={BAR_COLORS[idx % BAR_COLORS.length]}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      ) : (
        <div className="h-[220px] flex items-center justify-center">
          <p className="text-sm text-text-muted">No category data available</p>
        </div>
      )}
    </Card>
  )
}

export { CategoryChart }
