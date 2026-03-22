import { api, setToken, clearToken } from '@/lib/api'
import type { AuthTokens, User, LoginFormData, SignupFormData } from '@/types'

export const authService = {
  async login(data: LoginFormData): Promise<AuthTokens & { user: User }> {
    const result = await api.post<AuthTokens & { user: User }>('/auth/login', data)
    setToken(result.access_token)
    return result
  },

  async signup(data: SignupFormData): Promise<AuthTokens & { user: User }> {
    const result = await api.post<AuthTokens & { user: User }>('/auth/signup', data)
    setToken(result.access_token)
    return result
  },

  async refresh(): Promise<AuthTokens> {
    const result = await api.post<AuthTokens>('/auth/refresh')
    setToken(result.access_token)
    return result
  },

  async me(): Promise<User> {
    return api.get<User>('/auth/me')
  },

  logout(): void {
    clearToken()
  },
}
