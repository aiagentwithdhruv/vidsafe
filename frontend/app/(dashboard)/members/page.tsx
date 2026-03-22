'use client'

import { useState, useEffect } from 'react'
import { UserPlus, Trash2, Users } from 'lucide-react'
import { Header } from '@/components/layout/Header'
import { Card } from '@/components/ui/Card'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { Select } from '@/components/ui/Select'
import { Modal, ModalBody, ModalFooter } from '@/components/ui/Modal'
import { EmptyState } from '@/components/ui/EmptyState'
import { SkeletonTable } from '@/components/ui/Skeleton'
import { Badge } from '@/components/ui/Badge'
import { organizationsService } from '@/services/organizations'
import { formatRelative } from '@/lib/utils'
import type { User, UserRole } from '@/types'

const ROLE_OPTIONS = [
  { value: 'admin', label: 'Admin' },
  { value: 'lead', label: 'Lead' },
  { value: 'moderator', label: 'Moderator' },
  { value: 'viewer', label: 'Viewer' },
]

const ROLE_VARIANT: Record<UserRole, 'error' | 'warning' | 'info' | 'default'> = {
  admin: 'error',
  lead: 'warning',
  moderator: 'info',
  viewer: 'default',
}

export default function MembersPage() {
  const [members, setMembers] = useState<User[]>([])
  const [loading, setLoading] = useState(true)
  const [inviteOpen, setInviteOpen] = useState(false)
  const [inviteEmail, setInviteEmail] = useState('')
  const [inviteRole, setInviteRole] = useState<UserRole>('moderator')
  const [inviting, setInviting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    organizationsService
      .listMembers()
      .then(setMembers)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false))
  }, [])

  async function handleInvite(e: React.FormEvent) {
    e.preventDefault()
    setInviting(true)
    try {
      await organizationsService.inviteMember({ email: inviteEmail, role: inviteRole })
      setInviteOpen(false)
      setInviteEmail('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to invite')
    } finally {
      setInviting(false)
    }
  }

  async function handleRemove(userId: string) {
    if (!confirm('Remove this member?')) return
    await organizationsService.removeMember(userId)
    setMembers((m) => m.filter((u) => u.id !== userId))
  }

  return (
    <div className="flex flex-col flex-1">
      <Header
        title="Team Members"
        description={`${members.length} member${members.length !== 1 ? 's' : ''}`}
        action={
          <Button size="sm" onClick={() => setInviteOpen(true)}>
            <UserPlus className="w-4 h-4" />
            Invite Member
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
          <SkeletonTable rows={5} cols={4} />
        ) : members.length === 0 ? (
          <EmptyState
            icon={Users}
            title="No team members"
            description="Invite moderators and admins to your organization."
            action={
              <Button size="sm" onClick={() => setInviteOpen(true)}>
                <UserPlus className="w-4 h-4" />
                Invite Member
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
                    Member
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-text-muted uppercase tracking-wider">
                    Role
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-text-muted uppercase tracking-wider">
                    Last Active
                  </th>
                  <th className="px-4 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {members.map((member) => (
                  <tr key={member.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-full bg-brand flex items-center justify-center">
                          <span className="text-xs font-bold text-white">
                            {member.full_name.charAt(0).toUpperCase()}
                          </span>
                        </div>
                        <div>
                          <p className="font-medium text-text-primary">{member.full_name}</p>
                          <p className="text-xs text-text-muted">{member.email}</p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={ROLE_VARIANT[member.role]} className="capitalize">
                        {member.role}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-xs text-text-muted">
                      {member.last_active_at
                        ? formatRelative(member.last_active_at)
                        : 'Never'}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        onClick={() => handleRemove(member.id)}
                        className="p-1.5 rounded hover:bg-red-50 text-text-muted hover:text-error transition-colors"
                        title="Remove member"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Invite Modal */}
      <Modal
        open={inviteOpen}
        onClose={() => setInviteOpen(false)}
        title="Invite Team Member"
        description="Send an invitation to join your organization"
      >
        <form onSubmit={handleInvite}>
          <ModalBody className="space-y-4">
            <Input
              label="Email address"
              type="email"
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
              placeholder="colleague@example.com"
              required
            />
            <Select
              label="Role"
              options={ROLE_OPTIONS}
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value as UserRole)}
            />
          </ModalBody>
          <ModalFooter>
            <Button
              variant="tertiary"
              size="md"
              type="button"
              onClick={() => setInviteOpen(false)}
            >
              Cancel
            </Button>
            <Button type="submit" loading={inviting} size="md">
              Send Invite
            </Button>
          </ModalFooter>
        </form>
      </Modal>
    </div>
  )
}
