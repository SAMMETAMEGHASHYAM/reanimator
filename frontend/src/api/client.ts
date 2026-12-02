/// <reference types="vite/client" />
// API client — uses VITE_API_URL in production, relative path in dev (proxied by Vite)
const BASE = import.meta.env.VITE_API_URL ?? ''

export interface TranslateResponse {
  python: string
}

export interface CheckOkResponse {
  result: 'ok'
}

export interface CheckMismatchResponse {
  result: 'mismatch'
  inputs: string[]
  cobc_stdout: string
  python_stdout: string
}

export type CheckResponse = CheckOkResponse | CheckMismatchResponse

export interface ApiError {
  error: string
}

async function post<T>(path: string, body: unknown, timeoutMs = 120_000): Promise<T> {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), timeoutMs)
  try {
    const res = await fetch(`${BASE}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: ctrl.signal,
    })
    const data = await res.json()
    if (!res.ok) {
      // 422 from our API always has { error: string }
      throw new Error((data as ApiError).error ?? `HTTP ${res.status}`)
    }
    return data as T
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new Error('Request timed out. The equivalence check may still be running on the server.')
    }
    throw err
  } finally {
    clearTimeout(timer)
  }
}

export async function translate(source: string): Promise<TranslateResponse> {
  return post<TranslateResponse>('/translate', { source })
}

export async function check(source: string, maxExamples: number): Promise<CheckResponse> {
  return post<CheckResponse>('/check', { source, max_examples: maxExamples }, 300_000)
}

export async function healthz(): Promise<boolean> {
  try {
    const res = await fetch(`${BASE}/healthz`)
    return res.ok
  } catch {
    return false
  }
}
