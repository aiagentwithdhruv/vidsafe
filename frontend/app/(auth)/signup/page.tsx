'use client'

import { useState } from 'react'
import Link from 'next/link'
import { Shield } from 'lucide-react'
import { Input } from '@/components/ui/Input'
import { Button } from '@/components/ui/Button'
import { useAuth } from '@/hooks/useAuth'

export default function SignupPage() {
  const { signup } = useAuth()
  const [form, setForm] = useState({
    full_name: '',
    organization_name: '',
    email: '',
    password: '',
  })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const update =
    (field: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) =>
      setForm((prev) => ({ ...prev, [field]: e.target.value }))

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError(null)
    setLoading(true)
    try {
      await signup(form)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Signup failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-bg flex items-center justify-center px-4 py-12">
      <div className="w-full max-w-sm">
        {/* Logo */}
        <div className="flex items-center gap-2.5 justify-center mb-8">
          <div className="w-9 h-9 rounded-xl bg-brand flex items-center justify-center">
            <Shield className="w-5 h-5 text-white" />
          </div>
          <span className="text-xl font-bold text-text-primary">VidSafe</span>
        </div>

        <div className="bg-surface border border-border rounded-xl p-8 shadow-sm">
          <div className="mb-6">
            <h1 className="text-xl font-bold text-text-primary">Create your account</h1>
            <p className="mt-1 text-sm text-text-muted">
              Start moderating content with AI
            </p>
          </div>

          {error && (
            <div className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200">
              <p className="text-sm text-error">{error}</p>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <Input
              label="Full name"
              type="text"
              value={form.full_name}
              onChange={update('full_name')}
              placeholder="Jane Smith"
              required
              autoComplete="name"
            />
            <Input
              label="Organization name"
              type="text"
              value={form.organization_name}
              onChange={update('organization_name')}
              placeholder="Acme Inc."
              required
            />
            <Input
              label="Email address"
              type="email"
              value={form.email}
              onChange={update('email')}
              placeholder="you@example.com"
              required
              autoComplete="email"
            />
            <Input
              label="Password"
              type="password"
              value={form.password}
              onChange={update('password')}
              placeholder="Min. 8 characters"
              required
              autoComplete="new-password"
              hint="Use at least 8 characters"
            />
            <Button
              type="submit"
              loading={loading}
              className="w-full mt-2"
              size="lg"
            >
              Create account
            </Button>
          </form>

          <p className="mt-6 text-center text-sm text-text-muted">
            Already have an account?{' '}
            <Link href="/login" className="font-semibold text-brand hover:text-brand-hover">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  )
}
