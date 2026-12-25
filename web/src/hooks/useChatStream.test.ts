import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useChatStream, type StreamResult } from './useChatStream'

const encoder = new TextEncoder()

const citation = {
  id: 'booking-conflicts',
  title: 'Booking Conflict Resolution',
  path: 'corpus/booking-conflicts.md',
}

function sse(name: string, data: unknown): string {
  return `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`
}

function streamResponse(chunks: string[]): Response {
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk))
      controller.close()
    },
  })
  return new Response(body, { status: 200, headers: { 'Content-Type': 'text/event-stream' } })
}

function openStream(signal?: AbortSignal | null): Response {
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      controller.enqueue(encoder.encode(sse('token', { text: 'Partial' })))
      signal?.addEventListener('abort', () =>
        controller.error(new DOMException('Aborted', 'AbortError')),
      )
    },
  })
  return new Response(body, { status: 200 })
}

afterEach(() => {
  vi.unstubAllGlobals()
  window.sessionStorage.clear()
})

describe('useChatStream', () => {
  it('accumulates tokens and the citations event into a result', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () =>
        streamResponse([
          sse('token', { text: 'Check ' }),
          sse('token', { text: '[1].' }),
          sse('citations', { citations: [citation], grounded: true }),
          sse('done', {}),
        ]),
      ),
    )
    const { result } = renderHook(() => useChatStream())
    const results: Array<StreamResult | null> = []

    await act(async () => {
      results.push(await result.current.ask('How do I resolve a conflict?'))
    })

    expect(results[0]).toEqual({ text: 'Check [1].', citations: [citation], grounded: true })
    expect(result.current.streaming).toBe(false)
    expect(result.current.error).toBeNull()
  })

  it('reassembles an event split across network chunks', async () => {
    const event = sse('token', { text: 'Split' })
    vi.stubGlobal(
      'fetch',
      vi.fn(async () =>
        streamResponse([
          event.slice(0, 10),
          event.slice(10),
          sse('citations', { citations: [], grounded: false }),
          sse('done', {}),
        ]),
      ),
    )
    const { result } = renderHook(() => useChatStream())
    const results: Array<StreamResult | null> = []

    await act(async () => {
      results.push(await result.current.ask('q'))
    })

    expect(results[0]).toEqual({ text: 'Split', citations: [], grounded: false })
  })

  it('reports an error when the request fails', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response('{"detail":"unavailable"}', { status: 503 })),
    )
    const { result } = renderHook(() => useChatStream())
    const results: Array<StreamResult | null> = []

    await act(async () => {
      results.push(await result.current.ask('q'))
    })

    expect(results[0]).toBeNull()
    expect(result.current.error).toBe('Chat request failed with status 503')
  })

  it('sends the stored API key in the X-API-Key header', async () => {
    window.sessionStorage.setItem('copilot.apiKey', 'test-key-123')
    const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>(async () =>
      streamResponse([sse('done', {})]),
    )
    vi.stubGlobal('fetch', fetchMock)
    const { result } = renderHook(() => useChatStream())

    await act(async () => {
      await result.current.ask('q')
    })

    const init = fetchMock.mock.calls[0]?.[1]
    expect(new Headers(init?.headers).get('X-API-Key')).toBe('test-key-123')
  })

  it('reports the error event instead of returning a partial answer', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () =>
        streamResponse([
          sse('token', { text: 'Partial ' }),
          sse('error', { detail: 'Upstream service unavailable' }),
        ]),
      ),
    )
    const { result } = renderHook(() => useChatStream())
    const results: Array<StreamResult | null> = []

    await act(async () => {
      results.push(await result.current.ask('q'))
    })

    expect(results[0]).toBeNull()
    expect(result.current.error).toBe('Upstream service unavailable')
    expect(result.current.streaming).toBe(false)
  })

  it('aborts the in-flight request on unmount', async () => {
    const fetchMock = vi.fn(async (_url: string, init?: RequestInit) => openStream(init?.signal))
    vi.stubGlobal('fetch', fetchMock)
    const { result, unmount } = renderHook(() => useChatStream())

    act(() => {
      void result.current.ask('q')
    })
    await waitFor(() => expect(result.current.text).toBe('Partial'))
    const signal = fetchMock.mock.calls[0]?.[1]?.signal
    unmount()

    expect(signal?.aborted).toBe(true)
  })

  it('aborts the previous request when a new question starts', async () => {
    const fetchMock = vi.fn(async (_url: string, init?: RequestInit) => openStream(init?.signal))
    vi.stubGlobal('fetch', fetchMock)
    const { result } = renderHook(() => useChatStream())

    act(() => {
      void result.current.ask('first')
    })
    await waitFor(() => expect(result.current.text).toBe('Partial'))
    const firstSignal = fetchMock.mock.calls[0]?.[1]?.signal
    act(() => {
      void result.current.ask('second')
    })

    expect(firstSignal?.aborted).toBe(true)
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })
})
