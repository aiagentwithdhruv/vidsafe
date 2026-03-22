'use client'

import { useState, useEffect } from 'react'
import { Plus, Trash2, Webhook as WebhookIcon, Play, CheckCircle, XCircle } from 'lucide-react'
import { Header } from '@/components/layout/Header'
import { Card } from '@/components/ui/Card'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { Modal, ModalBody, ModalFooter } from '@/components/ui/Modal'
import { EmptyState } from '@/components/ui/EmptyState'
import { SkeletonTable } from '@/components/ui/Skeleton'
import { Badge } from '@/components/ui/Badge'
import { organizationsService } from '@/services/organizations'
import { formatRelative } from '@/lib/utils'
import type { Webhook, WebhookEvent } from '@/types'

const ALL_EVENTS: WebhookEvent[] = [
  'video.completed',
  'video.failed',
  'decision.made',
  'review.assigned',
  'review.decided',
]

export default function WebhooksPage() {
  const [webhooks, setWebhooks] = useState<Webhook[]>([])
  const [loading, setLoading] = useState(true)
  const [createOpen, setCreateOpen] = useState(false)
  const [url, setUrl] = useState('')
  const [description, setDescription] = useState('')
  const [selectedEvents, setSelectedEvents] = useState<WebhookEvent[]>(['video.completed', 'decision.made'])
  const [creating, setCreating] = useState(false)
  const [testing, setTesting] = useState<string | null>(null)
  const [testResult, setTestResult] = useState<{ id: string; success: boolean } | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    organizationsService
      .listWebhooks()
      .then(setWebhooks)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false))
  }, [])

  function toggleEvent(event: WebhookEvent) {
    setSelectedEvents((prev) =>
      prev.includes(event) ? prev.filter((e) => e !== event) : [...prev, event],
    )
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault()
    setCreating(true)
    try {
      const created = await organizationsService.createWebhook({
        url,
        description: description || undefined,
        events: selectedEvents,
      })
      setWebhooks((w) => [created, ...w])
      setCreateOpen(false)
      setUrl('')
      setDescription('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create webhook')
    } finally {
      setCreating(false)
    }
  }

  async function handleTest(id: string) {
    setTesting(id)
    try {
      const result = await organizationsService.testWebhook(id)
      setTestResult({ id, success: result.success })
      setTimeout(() => setTestResult(null), 3000)
    } finally {
      setTesting(null)
    }
  }

  async function handleDelete(id: string) {
    if (!confirm('Delete this webhook?')) return
    await organizationsService.deleteWebhook(id)
    setWebhooks((w) => w.filter((wh) => wh.id !== id))
  }

  return (
    <div className="flex flex-col flex-1">
      <Header
        title="Webhooks"
        description="Receive events when moderation decisions are made"
        action={
          <Button size="sm" onClick={() => setCreateOpen(true)}>
            <Plus className="w-4 h-4" />
            Add Webhook
          </Button>
        }
      />

      <div className="flex-1 p-6">
        {error && (
          <div className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200">
            <p className="text-sm text-error">{error}</p>
          </div>
        )}

        {loading ? (
          <SkeletonTable rows={4} cols={4} />
        ) : webhooks.length === 0 ? (
          <EmptyState
            icon={WebhookIcon}
            title="No webhooks configured"
            description="Add a webhook to receive real-time moderation events at your endpoint."
            action={
              <Button size="sm" onClick={() => setCreateOpen(true)}>
                <Plus className="w-4 h-4" />
                Add Webhook
              </Button>
            }
            className="bg-surface border border-border rounded-lg"
          />
        ) : (
          <div className="space-y-3">
            {webhooks.map((webhook) => (
              <Card key={webhook.id}>
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <code className="text-sm font-mono text-text-primary truncate max-w-sm">
                        {webhook.url}
                      </code>
                      <Badge variant={webhook.is_active ? 'success' : 'default'} dot>
                        {webhook.is_active ? 'Active' : 'Inactive'}
                      </Badge>
                      {webhook.failure_count > 0 && (
                        <Badge variant="error">{webhook.failure_count} failures</Badge>
                      )}
                    </div>
                    {webhook.description && (
                      <p className="text-xs text-text-muted mt-1">{webhook.description}</p>
                    )}
                    <div className="flex flex-wrap gap-1 mt-2">
                      {webhook.events.map((event) => (
                        <span
                          key={event}
                          className="text-xs font-mono bg-gray-100 text-text-muted px-2 py-0.5 rounded"
                        >
                          {event}
                        </span>
                      ))}
                    </div>
                    {webhook.last_delivery_at && (
                      <p className="text-xs text-text-muted mt-1">
                        Last delivery: {formatRelative(webhook.last_delivery_at)}
                        {webhook.last_delivery_status && (
                          <span
                            className={
                              webhook.last_delivery_status < 300
                                ? ' text-success'
                                : ' text-error'
                            }
                          >
                            {' '}({webhook.last_delivery_status})
                          </span>
                        )}
                      </p>
                    )}
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    {testResult?.id === webhook.id && (
                      <span className={testResult.success ? 'text-success' : 'text-error'}>
                        {testResult.success ? (
                          <CheckCircle className="w-4 h-4" />
                        ) : (
                          <XCircle className="w-4 h-4" />
                        )}
                      </span>
                    )}
                    <Button
                      variant="secondary"
                      size="sm"
                      loading={testing === webhook.id}
                      onClick={() => handleTest(webhook.id)}
                    >
                      <Play className="w-3 h-3" />
                      Test
                    </Button>
                    <button
                      onClick={() => handleDelete(webhook.id)}
                      className="p-1.5 rounded hover:bg-red-50 text-text-muted hover:text-error transition-colors"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>

      {/* Create Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Add Webhook"
        description="Receive HTTP POST events at your endpoint"
        size="md"
      >
        <form onSubmit={handleCreate}>
          <ModalBody className="space-y-4">
            <Input
              label="Endpoint URL"
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://your-app.com/webhooks/vidsafe"
              required
            />
            <Input
              label="Description (optional)"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="e.g. Production moderation events"
            />
            <div>
              <p className="text-sm font-medium text-text-primary mb-2">Events to subscribe</p>
              <div className="space-y-2">
                {ALL_EVENTS.map((event) => (
                  <label key={event} className="flex items-center gap-2.5 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={selectedEvents.includes(event)}
                      onChange={() => toggleEvent(event)}
                      className="w-4 h-4 rounded border-input-border accent-brand"
                    />
                    <span className="text-sm font-mono text-text-primary">{event}</span>
                  </label>
                ))}
              </div>
            </div>
          </ModalBody>
          <ModalFooter>
            <Button
              variant="tertiary"
              type="button"
              size="md"
              onClick={() => setCreateOpen(false)}
            >
              Cancel
            </Button>
            <Button type="submit" loading={creating} size="md">
              Add Webhook
            </Button>
          </ModalFooter>
        </form>
      </Modal>
    </div>
  )
}
