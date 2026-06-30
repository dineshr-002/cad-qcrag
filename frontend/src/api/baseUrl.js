const explicitBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim()

export const API_BASE_URL = explicitBaseUrl || (import.meta.env.DEV ? 'http://localhost:8200' : '')

export function apiUrl(path) {
  if (!path) return API_BASE_URL
  if (/^https?:\/\//i.test(path)) return path
  return `${API_BASE_URL}${path}`
}
