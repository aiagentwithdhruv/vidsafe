'use client'

import { useState, useEffect } from 'react'
import { Plus, Trash2, Bell } from 'lucide-react'
import { Header } from '@/components/layout/Header'
import { Card } from '@/components/ui/Card'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { Select } from '@/components/ui/Select'
import { Modal, ModalBody, ModalFooter } from '@/components/ui/Modal'
import { EmptyState } from '@/components/ui/EmptyState'
import { SkeletonCard } from '@/components/ui/Skeleton'
import { SeverityBadge } from '@/components/moderation/SeverityBadge'
import { Badge } from '@/components/ui/Badge'
import { organizationsService } from '@/services/organizations'
import type { AlertConfig, AlertChannel, SeverityLevel } from '@/types'

const CHANNEL_OPTIONS = [
  { value: 'slack', label: 'Slack' },
  { value: 'email', label: 'Email' },
  { value: 'webhook', label: 'Webhook' },
]

const SEVERITY_OPTIONS = [
  { value: 'critical', label: 'Critical only' },
  { value: 'high', label: 'High and above' },
  { value: 'medium', label: 'Medium and above' },
  { value: 'low', label: 'All severities' },
]

const CHANNEL_LABELS: Record<AlertChannel, string> = {
  slack: 'Slack',
  email: 'Email',
  webhook: 'Webhook',
}

export default function AlertsPage() {
  const [alerts, setAlerts] = useState<AlertConfig[]>([])
  const [loading, setLoading] = useState(true)
  const [createOpen, setCreateOpen] = useState(false)
  const [form, setForm] = useState({
    channel: 'slack' as AlertChannel,
    destination: '',
    severity_threshold: 'high' as SeverityLevel,
  })
  const [creating, setCreating] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    organizationsService
      .listAlerts()
      .then(setAlerts)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false))
  }, [])

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault()
    setCreating(true)
    try {
      const created = await organizationsService.createAlert(form)
      setAlerts((a) => [created, ...a])
      setCreateOpen(false)
      setForm({ channel: 'slack', destination: '', severity_threshold: 'high' })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create alert')
    } finally {
      setCreating(false)
    }
  }

  async function handleDelete(id: string) {
    if (!confirm('Delete this alert?')) return
    await organizationsService.deleteAlert(id)
    setAlerts((a) => a.filter((alert) => alert.id !== id))
  }

  async function handleToggle(alert: AlertConfig) {
    const updated = await organizationsService.updateAlert(alert.id, {
      is_active: !alert.is_active,
    })
    setAlerts((a) => a.map((x) => (x.id === alert.id ? updated : x)))
  }

  const destinationPlaceholder =
    form.channel === 'slack'
      ? 'https://hooks.slack.com/services/...'
      : form.channel === 'email'
        ? 'alerts@yourcompany.com'
        : 'https://your-app.com/alerts'

  return (
    <div className="flex flex-col flex-1">
      <Header
        title="Alerts"
        description="Get notified when critical content is detected"
        action={
          <Button size="sm" onClick={() => setCreateOpen(true)}>
            <Plus className="w-4 h-4" />
            Add Alert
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
          <div className="space-y-3">
            {Array.from({ length: 3 }).map((_, i) => <SkeletonCard key={i} />)}
          </div>
        ) : alerts.length === 0 ? (
          <EmptyState
            icon={Bell}
            title="No alerts configured"
            description="Set up Slack, email, or webhook alerts for critical content detections."
            action={
              <Button size="sm" onClick={() => setCreateOpen(true)}>
                <Plus className="w-4 h-4" />
                Add Alert
              </Button>
            }
            className="bg-surface border border-border rounded-lg"
          />
        ) : (
          <div className="space-y-3">
            {alerts.map((alert) => (
              <Card key={alert.id}>
                <div className="flex items-center justify-between gap-4">
                  <div className="flex items-center gap-3">
                    <div
                      className={`w-8 h-8 rounded-lg flex items-center justify-center ${
                        alert.is_active ? 'bg-brand/10' : 'bg-gray-100'
                      }`}
                    >
                      <Bell
                        className={`w-4 h-4 ${alert.is_active ? 'text-brand' : 'text-text-muted'}`}
                      />
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-semibold text-text-primary">
                          {CHANNEL_LABELS[alert.channel]}
                        </span>
                        <Badge variant={alert.is_active ? 'success' : 'default'} dot>
                          {alert.is_active ? 'Active' : 'Paused'}
                        </Badge>
                      </div>
                      <p className="text-xs text-text-muted mt-0.5 truncate max-w-xs">
                        {alert.destination}
                      </p>
                      <div className="flex items-center gap-2 mt-1">
                        <span className="text-xs text-text-muted">Threshold:</span>
                        <SeverityBadge severity={alert.severity_threshold} />
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => handleToggle(alert)}
                    >
                      {alert.is_active ? 'Pause' : 'Enable'}
                    </Button>
                    <button
                      onClick={() => handleDelete(alert.id)}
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
        title="Add Alert"
        description="Get notified when content exceeds your threshold"
      >
        <form onSubmit={handleCreate}>
          <ModalBody className="space-y-4">
            <Select
              label="Channel"
              options={CHANNEL_OPTIONS}
              value={form.channel}
              onChange={(e) =>
                setForm((f) => ({ ...f, channel: e.target.value as AlertChannel }))
              }
            />
            <Input
              label="Destination"
              type={form.channel === 'email' ? 'email' : 'url'}
              value={form.destination}
              onChange={(e) => setForm((f) => ({ ...f, destination: e.target.value }))}
              placeholder={destinationPlaceholder}
              required
            />
            <Select
              label="Severity threshold"
              options={SEVERITY_OPTIONS}
              value={form.severity_threshold}
              onChange={(e) =>
                setForm((f) => ({
                  ...f,
                  severity_threshold: e.target.value as SeverityLevel,
                }))
              }
            />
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
              Add Alert
            </Button>
          </ModalFooter>
        </form>
      </Modal>
    </div>
  )
}
