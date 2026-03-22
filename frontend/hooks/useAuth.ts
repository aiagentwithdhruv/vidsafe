'use client'

import { useState, useEffect, useCallback } from 'react'
import { useRouter } from 'next/navigation'
import { authService } from '@/services/auth'
import { TOKEN_KEY } from '@/lib/constants'
import type { User, LoginFormData, SignupFormData } from '@/types'

interface AuthState {
  user: User | null
  loading: boolean
  error: string | null
}

export function useAuth() {
  const router = useRouter()
  const [state, setState] = useState<AuthState>({
    user: null,
    loading: true,
    error: null,
  })

  const loadUser = useCallback(async () => {
    const token =
      typeof window !== 'undefined' ? localStorage.getItem(TOKEN_KEY) : null
    if (!token) {
      setState({ user: null, loading: false, error: null })
      return
    }
    try {
      const user = await authService.me()
      setState({ user, loading: false, error: null })
    } catch {
      setState({ user: null, loading: false, error: null })
    }
  }, [])

  useEffect(() => {
    loadUser()
  }, [loadUser])

  const login = useCallback(
    async (data: LoginFormData) => {
      setState((s) => ({ ...s, loading: true, error: null }))
      try {
        const result = await authService.login(data)
        setState({ user: result.user, loading: false, error: null })
        router.push('/dashboard')
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Login failed'
        setState((s) => ({ ...s, loading: false, error: message }))
        throw err
      }
    },
    [router],
  )

  const signup = useCallback(
    async (data: SignupFormData) => {
      setState((s) => ({ ...s, loading: true, error: null }))
      try {
        const result = await authService.signup(data)
        setState({ user: result.user, loading: false, error: null })
        router.push('/dashboard')
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Signup failed'
        setState((s) => ({ ...s, loading: false, error: message }))
        throw err
      }
    },
    [router],
  )

  const logout = useCallback(() => {
    authService.logout()
    setState({ user: null, loading: false, error: null })
    router.push('/login')
  }, [router])

  return {
    user: state.user,
    loading: state.loading,
    error: state.error,
    login,
    signup,
    logout,
    isAuthenticated: state.user !== null,
  }
}
