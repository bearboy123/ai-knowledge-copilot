import { useCallback, useEffect, useRef, useState } from 'react'
import type { Citation } from '../api'
import { authHeaders } from '../apiKey'

export interface StreamResult {
  text: string
  citations: Citation[]
  grounded: boolean
}

export interface StreamState extends StreamResult {
  streaming: boolean
  error: string | null
}

interface SseEvent {
  name: string
  data: Record<string, unknown>
}

const initialState: StreamState = {
  text: '',
  citations: [],
  grounded: false,
  streaming: false,
  error: null,
}

function parseEvent(block: string): SseEvent | null {
  let name = 'message'
  let payload = ''
  for (const line of block.split('\n')) {
    if (line.startsWith('event: ')) name = line.slice('event: '.length)
    else if (line.startsWith('data: ')) payload += line.slice('data: '.length)
  }
  if (!payload) return null
  return { name, data: JSON.parse(payload) as Record<string, unknown> }
}

export function useChatStream() {
  const [state, setState] = useState<StreamState>(initialState)
  const controllerRef = useRef<AbortController | null>(null)

  const patch = useCallback((changes: Partial<StreamState>) => {
    setState((current) => ({ ...current, ...changes }))
  }, [])

  const ask = useCallback(
    async (question: string): Promise<StreamResult | null> => {
      controllerRef.current?.abort()
      const controller = new AbortController()
      controllerRef.current = controller
      setState({ ...initialState, streaming: true })

      let text = ''
      let citations: Citation[] = []
      let grounded = false
      try {
        const response = await fetch('/api/chat/stream', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', ...authHeaders() },
          body: JSON.stringify({ question }),
          signal: controller.signal,
        })
        if (!response.ok || !response.body) {
          throw new Error(`Chat request failed with status ${response.status}`)
        }

        const reader = response.body.getReader()
        const decoder = new TextDecoder()
        let buffer = ''
        for (;;) {
          const { done, value } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })
          const blocks = buffer.split('\n\n')
          buffer = blocks.pop() ?? ''
          for (const block of blocks) {
            const event = parseEvent(block)
            if (!event) continue
            if (event.name === 'token') {
              text += String(event.data.text ?? '')
              patch({ text })
            } else if (event.name === 'citations') {
              citations = (event.data.citations as Citation[] | undefined) ?? []
              grounded = Boolean(event.data.grounded)
              patch({ citations, grounded })
            } else if (event.name === 'error') {
              throw new Error(String(event.data.detail ?? 'Chat request failed'))
            }
          }
        }

        if (controller.signal.aborted) return null
        patch({ streaming: false })
        return { text, citations, grounded }
      } catch (caught) {
        if (controller.signal.aborted) return null
        patch({
          streaming: false,
          error: caught instanceof Error ? caught.message : 'Chat request failed',
        })
        return null
      }
    },
    [patch],
  )

  useEffect(() => {
    return () => controllerRef.current?.abort()
  }, [])

  return { ...state, ask }
}
