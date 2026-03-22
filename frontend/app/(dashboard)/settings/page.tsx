'use client'

import { useState, useEffect } from 'react'
import { Save, Building2 } from 'lucide-react'
import { Header } from '@/components/layout/Header'
import { Card } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import { Button } from '@/components/ui/Button'
import { useAuth } from '@/hooks/useAuth'
import { organizationsService } from '@/services/organizations'
import type { Organization } from '@/types'

export default function SettingsPage() {
  const { user } = useAuth()
  const [org, setOrg] = useState<Organization | null>(null)
  const [name, setName] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState(false)

  useEffect(() => {
    organizationsService
      .getMe()
      .then((o) => {
        setOrg(o)
        setName(o.name)
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false))
  }, [])

  async function handleSave(e: React.FormEvent) {
    e.preventDefault()
    setSaving(true)
    setError(null)
    setSuccess(false)
    try {
      const updated = await organizationsService.updateMe({ name })
      setOrg(updated)
      setSuccess(true)
      setTimeout(() => setSuccess(false), 3000)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="flex flex-col flex-1">
      <Header title="Settings" description="Organization settings" />

      <div className="flex-1 p-6 max-w-2xl space-y-5">
        {error && (
          <div className="p-3 rounded-lg bg-red-50 border border-red-200">
            <p className="text-sm text-error">{error}</p>
          </div>
        )}
        {success && (
          <div className="p-3 rounded-lg bg-green-50 border border-green-200">
            <p className="text-sm text-success">Settings saved successfully.</p>
          </div>
        )}

        {/* Org Info */}
        <Card title="Organization" description="Update your organization name and details">
          <form onSubmit={handleSave} className="mt-4 space-y-4">
            <Input
              label="Organization name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
            {org && (
              <div>
                <p className="text-xs text-text-muted mb-1">Organization ID</p>
                <p className="text-sm font-mono text-text-muted bg-gray-50 px-3 py-2 rounded-lg border border-border">
                  {org.id}
                </p>
              </div>
            )}
            {org && (
              <div>
                <p className="text-xs text-text-muted mb-1">Plan</p>
                <p className="text-sm font-medium capitalize">{org.plan}</p>
              </div>
            )}
            <Button type="submit" loading={saving} size="md">
              <Save className="w-4 h-4" />
              Save Changes
            </Button>
          </form>
        </Card>

        {/* Current User */}
        {user && (
          <Card title="Your Profile">
            <dl className="mt-4 space-y-3">
              <div>
                <dt className="text-xs text-text-muted">Name</dt>
                <dd className="text-sm font-medium text-text-primary mt-0.5">{user.full_name}</dd>
              </div>
              <div>
                <dt className="text-xs text-text-muted">Email</dt>
                <dd className="text-sm font-medium text-text-primary mt-0.5">{user.email}</dd>
              </div>
              <div>
                <dt className="text-xs text-text-muted">Role</dt>
                <dd className="text-sm font-medium text-text-primary capitalize mt-0.5">{user.role}</dd>
              </div>
            </dl>
          </Card>
        )}
      </div>
    </div>
  )
}
