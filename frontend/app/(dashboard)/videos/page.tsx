'use client'

import { useState } from 'react'
import { Header } from '@/components/layout/Header'
import { VideoList } from '@/components/videos/VideoList'
import { Select } from '@/components/ui/Select'
import { Input } from '@/components/ui/Input'
import { useVideoList } from '@/hooks/useVideos'
import { Search } from 'lucide-react'

const STATUS_OPTIONS = [
  { value: '', label: 'All statuses' },
  { value: 'pending', label: 'Pending' },
  { value: 'completed', label: 'Completed' },
  { value: 'failed', label: 'Failed' },
]

const DECISION_OPTIONS = [
  { value: '', label: 'All decisions' },
  { value: 'approve', label: 'Approved' },
  { value: 'flag', label: 'Flagged' },
  { value: 'restrict', label: 'Restricted' },
  { value: 'remove', label: 'Removed' },
]

export default function VideosPage() {
  const [status, setStatus] = useState('')
  const [decision, setDecision] = useState('')
  const [search, setSearch] = useState('')

  const { data, loading, error } = useVideoList({
    status: status || undefined,
    decision: decision || undefined,
    search: search || undefined,
    per_page: 50,
  })

  const items = data?.data ?? []
  const total = data?.total ?? 0

  return (
    <div className="flex flex-col flex-1">
      <Header
        title="Videos"
        description={total > 0 ? `${total} video${total !== 1 ? 's' : ''}` : 'Video library'}
      />

      <div className="flex-1 p-6 space-y-5">
        {/* Filters */}
        <div className="flex items-center gap-3 flex-wrap">
          <div className="w-56">
            <Input
              placeholder="Search by title..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              leftIcon={<Search className="w-4 h-4" />}
            />
          </div>
          <div className="w-44">
            <Select
              options={STATUS_OPTIONS}
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              placeholder="All statuses"
            />
          </div>
          <div className="w-44">
            <Select
              options={DECISION_OPTIONS}
              value={decision}
              onChange={(e) => setDecision(e.target.value)}
              placeholder="All decisions"
            />
          </div>
        </div>

        <VideoList items={items} loading={loading} error={error} />
      </div>
    </div>
  )
}
