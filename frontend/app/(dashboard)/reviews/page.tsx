'use client'

import { useState } from 'react'
import { Header } from '@/components/layout/Header'
import { ReviewQueue } from '@/components/reviews/ReviewQueue'
import { Select } from '@/components/ui/Select'
import { useReviewList } from '@/hooks/useReviews'
import type { SeverityLevel } from '@/types'

const SEVERITY_OPTIONS = [
  { value: '', label: 'All severities' },
  { value: 'critical', label: 'Critical' },
  { value: 'high', label: 'High' },
  { value: 'medium', label: 'Medium' },
  { value: 'low', label: 'Low' },
]

const SORT_OPTIONS = [
  { value: 'priority_desc', label: 'Priority (highest first)' },
  { value: 'created_asc', label: 'Oldest first' },
  { value: 'created_desc', label: 'Newest first' },
]

export default function ReviewsPage() {
  const [severity, setSeverity] = useState('')
  const [sort, setSort] = useState<'priority_desc' | 'created_asc' | 'created_desc'>('priority_desc')

  const { data, loading, error } = useReviewList({
    status: 'pending',
    severity: severity || undefined,
    sort,
    per_page: 50,
  })

  const items = data?.data ?? []
  const total = data?.total ?? 0

  return (
    <div className="flex flex-col flex-1">
      <Header
        title="Review Queue"
        description={total > 0 ? `${total} item${total !== 1 ? 's' : ''} pending review` : 'Review queue'}
      />

      <div className="flex-1 p-6 space-y-5">
        {/* Filters */}
        <div className="flex items-center gap-3">
          <div className="w-44">
            <Select
              options={SEVERITY_OPTIONS}
              value={severity}
              onChange={(e) => setSeverity(e.target.value)}
              placeholder="All severities"
            />
          </div>
          <div className="w-52">
            <Select
              options={SORT_OPTIONS}
              value={sort}
              onChange={(e) =>
                setSort(e.target.value as 'priority_desc' | 'created_asc' | 'created_desc')
              }
            />
          </div>
        </div>

        <ReviewQueue items={items} loading={loading} error={error} />
      </div>
    </div>
  )
}
