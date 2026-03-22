import { API_BASE_URL, TOKEN_KEY } from '@/lib/constants'
import type { ApiError } from '@/types'

// ─── Error Class ───────────────────────────────────────────────────────────────

export class ApiRequestError extends Error {
  constructor(
    public readonly code: string,
    message: string,
    public readonly status: number,
    public readonly details?: Record<string, unknown>,
  ) {
    super(message)
    this.name = 'ApiRequestError'
  }
}

// ─── Token Helpers (client-side only) ─────────────────────────────────────────

function getToken(): string | null {
  if (typeof window === 'undefined') return null
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string): void {
  if (typeof window === 'undefined') return
  localStorage.setItem(TOKEN_KEY, token)
}

export function clearToken(): void {
  if (typeof window === 'undefined') return
  localStorage.removeItem(TOKEN_KEY)
}

// ─── Core Fetch Wrapper ────────────────────────────────────────────────────────

async function request<T>(
  method: string,
  path: string,
  options: {
    body?: unknown
    params?: Record<string, string | number | boolean | undefined>
    isFormData?: boolean
  } = {},
): Promise<T> {
  const token = getToken()

  const url = new URL(`${API_BASE_URL}${path}`)
  if (options.params) {
    Object.entries(options.params).forEach(([k, v]) => {
      if (v !== undefined) url.searchParams.set(k, String(v))
    })
  }

  const headers: Record<string, string> = {}
  if (token) headers['Authorization'] = `Bearer ${token}`
  if (!options.isFormData && options.body !== undefined) {
    headers['Content-Type'] = 'application/json'
  }

  const res = await fetch(url.toString(), {
    method,
    headers,
    body:
      options.isFormData
        ? (options.body as FormData)
        : options.body !== undefined
          ? JSON.stringify(options.body)
          : undefined,
  })

  if (res.status === 204) return undefined as T

  let json: { data: T; error: ApiError | null } | null = null
  try {
    json = await res.json()
  } catch {
    throw new ApiRequestError(
      'PARSE_ERROR',
      'Failed to parse server response',
      res.status,
    )
  }

  if (!res.ok || json?.error) {
    const err = json?.error
    throw new ApiRequestError(
      err?.code ?? 'UNKNOWN',
      err?.message ?? `Request failed with status ${res.status}`,
      res.status,
      err?.details,
    )
  }

  return json.data as T
}

// ─── HTTP Methods ──────────────────────────────────────────────────────────────

export const api = {
  get<T>(
    path: string,
    params?: Record<string, string | number | boolean | undefined>,
  ): Promise<T> {
    return request<T>('GET', path, { params })
  },

  post<T>(path: string, body?: unknown): Promise<T> {
    return request<T>('POST', path, { body })
  },

  postForm<T>(path: string, formData: FormData): Promise<T> {
    return request<T>('POST', path, { body: formData, isFormData: true })
  },

  patch<T>(path: string, body?: unknown): Promise<T> {
    return request<T>('PATCH', path, { body })
  },

  put<T>(path: string, body?: unknown): Promise<T> {
    return request<T>('PUT', path, { body })
  },

  delete<T>(path: string): Promise<T> {
    return request<T>('DELETE', path)
  },
}
