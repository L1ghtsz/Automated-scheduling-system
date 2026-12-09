export function getApiBaseUrl(): string {
  const custom = localStorage.getItem('api_base_url')
  if (custom && custom.trim()) return custom.trim().replace(/\/+$/, '')
  const envUrl = import.meta.env.VITE_API_URL
  if (envUrl && String(envUrl).trim()) return String(envUrl).trim().replace(/\/+$/, '')
  return ''
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const base = getApiBaseUrl()
  const res = await fetch(`${base}${path}`, init)
  if (!res.ok) {
    let detail: any = null
    try {
      detail = await res.json()
    } catch {
      detail = await res.text()
    }
    const err: any = new Error(
      typeof detail?.detail === 'string' ? detail.detail : `HTTP ${res.status}`
    )
    err.status = res.status
    err.detail = detail?.detail ?? detail
    throw err
  }
  return res.json() as Promise<T>
}

export function apiUrl(path: string): string {
  return `${getApiBaseUrl()}${path}`
}
