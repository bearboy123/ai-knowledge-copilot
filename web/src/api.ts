import { authHeaders } from './apiKey'

export interface Citation {
  id: string
  title: string
  path: string
}

export interface ChatResponse {
  answer: string
  citations: Citation[]
  grounded: boolean
}

export interface Source extends Citation {
  text: string
}

export async function chat(question: string): Promise<ChatResponse> {
  const response = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body: JSON.stringify({ question }),
  })
  if (!response.ok) {
    throw new Error(`Chat request failed with status ${response.status}`)
  }
  return (await response.json()) as ChatResponse
}

export async function getSource(id: string): Promise<Source> {
  const response = await fetch(`/api/sources/${encodeURIComponent(id)}`, {
    headers: authHeaders(),
  })
  if (!response.ok) {
    throw new Error(`Source request failed with status ${response.status}`)
  }
  return (await response.json()) as Source
}
