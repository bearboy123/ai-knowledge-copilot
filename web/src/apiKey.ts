const STORAGE_KEY = 'copilot.apiKey'

export function getApiKey(): string {
  return window.sessionStorage.getItem(STORAGE_KEY) ?? ''
}

export function setApiKey(key: string): void {
  if (key) window.sessionStorage.setItem(STORAGE_KEY, key)
  else window.sessionStorage.removeItem(STORAGE_KEY)
}

export function authHeaders(): Record<string, string> {
  const key = getApiKey()
  return key ? { 'X-API-Key': key } : {}
}
