'use client'

import { useState, useEffect } from 'react'
import { Plus, Copy, Trash2, Key, Eye, EyeOff } from 'lucide-react'
import { Header } from '@/components/layout/Header'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { Modal, ModalBody, ModalFooter } from '@/components/ui/Modal'
import { EmptyState } from '@/components/ui/EmptyState'
import { SkeletonTable } from '@/components/ui/Skeleton'
import { Badge } from '@/components/ui/Badge'
import { organizationsService } from '@/services/organizations'
import { formatRelative, formatDate } from '@/lib/utils'
import type { ApiKey } from '@/types'

export default function ApiKeysPage() {
  const [keys, setKeys] = useState<ApiKey[]>([])
  const [loading, setLoading] = useState(true)
  const [createOpen, setCreateOpen] = useState(false)
  const [newKeyName, setNewKeyName] = useState('')
  const [creating, setCreating] = useState(false)
  const [newKey, setNewKey] = useState<ApiKey | null>(null)
  const [showSecret, setShowSecret] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    organizationsService
      .listApiKeys()
      .then(setKeys)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false))
  }, [])

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault()
    setCreating(true)
    try {
      const created = await organizationsService.createApiKey({
        name: newKeyName,
        scopes: ['read', 'write'],
      })
      setKeys((k) => [created, ...k])
      setNewKey(created)
      setCreateOpen(false)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create API key')
    } finally {
      setCreating(false)
    }
  }

  async function handleRevoke(id: string) {
    if (!confirm('Revoke this API key? This cannot be undone.')) return
    await organizationsService.revokeApiKey(id)
    setKeys((k) => k.filter((key) => key.id !== id))
  }

  function copyToClipboard(text: string) {
    navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="flex flex-col flex-1">
      <Header
        title="API Keys"
        description="Manage API keys for programmatic access"
        action={
          <Button size="sm" onClick={() => setCreateOpen(true)}>
            <Plus className="w-4 h-4" />
            New API Key
          </Button>
        }
      />

      <div className="flex-1 p-6">
        {error && (
          <div className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200">
            <p className="text-sm text-error">{error}</p>
          </div>
        )}

        {/* New key reveal */}
        {newKey?.key_secret && (
          <div className="mb-5 p-4 rounded-lg bg-amber-50 border border-amber-200">
            <p className="text-sm font-semibold text-warning mb-2">
              Copy your API key — it will not be shown again
            </p>
            <div className="flex items-center gap-2">
              <code className="flex-1 text-xs font-mono bg-white px-3 py-2 rounded border border-amber-200 break-all">
                {showSecret ? newKey.key_secret : '•'.repeat(40)}
              </code>
              <button
                onClick={() => setShowSecret((v) => !v)}
                className="p-1.5 rounded hover:bg-amber-100 text-warning"
              >
                {showSecret ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
              <button
                onClick={() => newKey.key_secret && copyToClipboard(newKey.key_secret)}
                className="p-1.5 rounded hover:bg-amber-100 text-warning"
              >
                <Copy className="w-4 h-4" />
              </button>
            </div>
            {copied && <p className="text-xs text-success mt-1">Copied to clipboard</p>}
          </div>
        )}

        {loading ? (
          <SkeletonTable rows={4} cols={4} />
        ) : keys.length === 0 ? (
          <EmptyState
            icon={Key}
            title="No API keys"
            description="Create an API key to authenticate programmatic requests."
            action={
              <Button size="sm" onClick={() => setCreateOpen(true)}>
                <Plus className="w-4 h-4" />
                Create API Key
              </Button>
            }
            className="bg-surface border border-border rounded-lg"
          />
        ) : (
          <div className="bg-surface border border-border rounded-lg overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border bg-gray-50">
                  <th className="px-4 py-3 text-left text-xs font-semibold text-text-muted uppercase tracking-wider">
                    Name
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-text-muted uppercase tracking-wider">
                    Prefix
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-text-muted uppercase tracking-wider">
                    Status
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-text-muted uppercase tracking-wider">
                    Last Used
                  </th>
                  <th className="px-4 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {keys.map((key) => (
                  <tr key={key.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3 font-medium text-text-primary">{key.name}</td>
                    <td className="px-4 py-3">
                      <code className="text-xs font-mono bg-gray-100 px-2 py-0.5 rounded">
                        {key.key_prefix}...
                      </code>
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={key.is_active ? 'success' : 'default'} dot>
                        {key.is_active ? 'Active' : 'Revoked'}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-xs text-text-muted">
                      {key.last_used_at ? formatRelative(key.last_used_at) : 'Never'}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {key.is_active && (
                        <button
                          onClick={() => handleRevoke(key.id)}
                          className="p-1.5 rounded hover:bg-red-50 text-text-muted hover:text-error transition-colors"
                          title="Revoke key"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Create Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create API Key"
        description="API keys grant programmatic access to VidSafe"
      >
        <form onSubmit={handleCreate}>
          <ModalBody>
            <Input
              label="Key name"
              value={newKeyName}
              onChange={(e) => setNewKeyName(e.target.value)}
              placeholder="e.g. Production Backend"
              required
              hint="Give this key a descriptive name so you remember where it's used."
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
              Create Key
            </Button>
          </ModalFooter>
        </form>
      </Modal>
    </div>
  )
}
