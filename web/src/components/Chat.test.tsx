import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Chat } from './Chat'

const citations = [
  { id: 'booking-conflicts', title: 'Booking Conflict Resolution', path: 'corpus/booking-conflicts.md' },
  { id: 'booking-support', title: 'Escalating Booking Issues', path: 'corpus/booking-support.md' },
]

const groundedEvents = [
  sseEvent('token', { text: 'Check for overlapping reservations before changing a booking [1]. ' }),
  sseEvent('token', { text: 'Escalate unresolved conflicts [2].' }),
  sseEvent('citations', { citations, grounded: true }),
  sseEvent('done', {}),
]

const sourceBodies: Record<string, object> = {
  'booking-conflicts': {
    id: 'booking-conflicts',
    title: 'Booking Conflict Resolution',
    path: 'corpus/booking-conflicts.md',
    text: 'Check for overlapping reservations before changing a booking.',
  },
}

function sseEvent(name: string, data: unknown): string {
  return `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`
}

function sseResponse(events: string[]): Response {
  return new Response(events.join(''), {
    status: 200,
    headers: { 'Content-Type': 'text/event-stream' },
  })
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('Chat', () => {
  let fetchMock: ReturnType<typeof vi.fn>

  beforeEach(() => {
    fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input)
      if (url === '/api/chat/stream') return sseResponse(groundedEvents)
      const sourceId = url.replace('/api/sources/', '')
      if (sourceBodies[sourceId]) return jsonResponse(sourceBodies[sourceId])
      return jsonResponse({ detail: 'Source not found' }, 404)
    })
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    window.sessionStorage.clear()
  })

  it('sends a question and shows the answer with citation chips', async () => {
    render(<Chat />)

    fireEvent.change(screen.getByLabelText('Question'), {
      target: { value: 'How do I resolve a booking conflict?' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Send' }))

    expect(await screen.findByRole('button', { name: '[1]' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '[2]' })).toBeInTheDocument()
    await waitFor(() =>
      expect(screen.getAllByText(/Check for overlapping reservations/)).toHaveLength(1),
    )
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/chat/stream',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ question: 'How do I resolve a booking conflict?' }),
      }),
    )
  })

  it('sends the API key typed in the key field with the question', async () => {
    render(<Chat />)

    fireEvent.change(screen.getByLabelText('API key'), { target: { value: 'test-key-123' } })
    fireEvent.change(screen.getByLabelText('Question'), {
      target: { value: 'How do I resolve a booking conflict?' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Send' }))
    await screen.findByRole('button', { name: '[1]' })

    const init = fetchMock.mock.calls.find(([url]) => url === '/api/chat/stream')?.[1]
    expect(new Headers(init?.headers).get('X-API-Key')).toBe('test-key-123')
  })

  it('opens the source panel with the source text when a citation chip is clicked', async () => {
    render(<Chat />)

    fireEvent.change(screen.getByLabelText('Question'), {
      target: { value: 'How do I resolve a booking conflict?' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Send' }))
    fireEvent.click(await screen.findByRole('button', { name: '[1]' }))

    const panel = await screen.findByRole('complementary', { name: 'Source panel' })
    await waitFor(() =>
      expect(
        within(panel).getByText('Check for overlapping reservations before changing a booking.'),
      ).toBeInTheDocument(),
    )
    expect(within(panel).getByText('Booking Conflict Resolution')).toBeInTheDocument()
    expect(fetchMock.mock.calls.map(([url]) => url)).toContain('/api/sources/booking-conflicts')
  })

  it('marks an ungrounded answer with a badge and no citation chips', async () => {
    fetchMock.mockResolvedValueOnce(
      sseResponse([
        sseEvent('token', { text: "I don't know." }),
        sseEvent('citations', { citations: [], grounded: false }),
        sseEvent('done', {}),
      ]),
    )
    render(<Chat />)

    fireEvent.change(screen.getByLabelText('Question'), {
      target: { value: 'Unrelated question' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Send' }))

    expect(await screen.findByText('No grounded answer')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^\[\d\]$/ })).not.toBeInTheDocument()
  })
})
