'use client'

import { useState } from 'react'
import Link from 'next/link'
import { Plus, ShieldCheck, CheckCircle2 } from 'lucide-react'
import { Header } from '@/components/layout/Header'
import { Card } from '@/components/ui/Card'
import { Button } from '@/components/ui/Button'
import { Badge } from '@/components/ui/Badge'
import { SkeletonCard } from '@/components/ui/Skeleton'
import { EmptyState } from '@/components/ui/EmptyState'
import { usePolicyList } from '@/hooks/usePolicies'
import { formatDateTime } from '@/lib/utils'
import type { Policy } from '@/types'

const STATUS_VARIANT: Record<Policy['status'], 'success' | 'default' | 'info'> = {
  active: 'success',
  draft: 'default',
  archived: 'info',
}

export default function PoliciesPage() {
  const { data, loading, error, refetch } = usePolicyList()
  const items = data?.data ?? []

  return (
    <div className="flex flex-col flex-1">
      <Header
        title="Policies"
        description="Manage content moderation thresholds"
        action={
          <Button size="sm">
            <Plus className="w-4 h-4" />
            New Policy
          </Button>
        }
      />

      <div className="flex-1 p-6">
        {loading ? (
          <div className="grid gap-4">
            {Array.from({ length: 3 }).map((_, i) => <SkeletonCard key={i} />)}
          </div>
        ) : error ? (
          <div className="p-3 rounded-lg bg-red-50 border border-red-200">
            <p className="text-sm text-error">{error}</p>
          </div>
        ) : items.length === 0 ? (
          <EmptyState
            icon={ShieldCheck}
            title="No policies yet"
            description="Create a policy to configure content moderation thresholds for your organization."
            action={
              <Button size="sm">
                <Plus className="w-4 h-4" />
                Create Policy
              </Button>
            }
            className="bg-surface border border-border rounded-lg"
          />
        ) : (
          <div className="space-y-3">
            {items.map((policy) => (
              <Link key={policy.id} href={`/policies/${policy.id}`}>
                <div className="bg-surface border border-border rounded-lg p-5 hover:border-brand/30 transition-colors cursor-pointer">
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex items-center gap-3">
                      {policy.status === 'active' && (
                        <CheckCircle2 className="w-5 h-5 text-success shrink-0" />
                      )}
                      <div>
                        <p className="font-semibold text-text-primary">{policy.name}</p>
                        {policy.description && (
                          <p className="text-sm text-text-muted mt-0.5">{policy.description}</p>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-3 shrink-0">
                      <Badge variant={STATUS_VARIANT[policy.status]}>
                        {policy.status === 'active' ? 'Active' : policy.status === 'draft' ? 'Draft' : 'Archived'}
                      </Badge>
                      <span className="text-xs text-text-muted">v{policy.version}</span>
                    </div>
                  </div>
                  <div className="mt-3 grid grid-cols-3 gap-4 text-xs">
                    <div>
                      <span className="text-text-muted">Nudity threshold</span>
                      <span className="ml-2 font-medium">
                        {Math.round(policy.thresholds.nudity_threshold * 100)}%
                      </span>
                    </div>
                    <div>
                      <span className="text-text-muted">Violence threshold</span>
                      <span className="ml-2 font-medium">
                        {Math.round(policy.thresholds.violence_threshold * 100)}%
                      </span>
                    </div>
                    <div>
                      <span className="text-text-muted">Auto-moderate at</span>
                      <span className="ml-2 font-medium">
                        {Math.round(policy.thresholds.auto_moderate_confidence * 100)}%
                      </span>
                    </div>
                  </div>
                  {policy.activated_at && (
                    <p className="text-xs text-text-muted mt-3">
                      Activated {formatDateTime(policy.activated_at)}
                    </p>
                  )}
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
