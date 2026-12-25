import { useState } from 'react'
import { getSource, type Citation, type Source } from '../api'
import { getApiKey, setApiKey } from '../apiKey'
import { useChatStream } from '../hooks/useChatStream'
import { SourcePanel } from './SourcePanel'

interface Message {
  role: 'user' | 'assistant'
  text: string
  citations?: Citation[]
  grounded?: boolean
}

export function Chat() {
  const [question, setQuestion] = useState('')
  const [apiKey, setApiKeyValue] = useState(getApiKey)
  const [messages, setMessages] = useState<Message[]>([])
  const [sourceError, setSourceError] = useState<string | null>(null)
  const [source, setSource] = useState<Source | null>(null)
  const stream = useChatStream()
  const error = stream.error ?? sourceError

  async function send() {
    const text = question.trim()
    if (!text || stream.streaming) return
    setQuestion('')
    setSourceError(null)
    setMessages((previous) => [...previous, { role: 'user', text }])
    const result = await stream.ask(text)
    if (result) {
      setMessages((previous) => [
        ...previous,
        {
          role: 'assistant',
          text: result.text,
          citations: result.citations,
          grounded: result.grounded,
        },
      ])
    }
  }

  async function openCitation(citation: Citation) {
    setSourceError(null)
    try {
      setSource(await getSource(citation.id))
    } catch (caught) {
      setSourceError(caught instanceof Error ? caught.message : 'Could not load the source')
    }
  }

  return (
    <div className="chat-layout">
      <section className="chat">
        <ol className="messages">
          {messages.map((message, index) => (
            <li key={index} className={`message ${message.role}`}>
              <p>{message.text}</p>
              {message.grounded === false && (
                <span className="badge">No grounded answer</span>
              )}
              {message.citations && message.citations.length > 0 && (
                <div className="citations">
                  {message.citations.map((citation, citationIndex) => (
                    <button
                      key={citation.id}
                      type="button"
                      className="citation-chip"
                      title={citation.title}
                      onClick={() => openCitation(citation)}
                    >
                      [{citationIndex + 1}]
                    </button>
                  ))}
                </div>
              )}
            </li>
          ))}
          {stream.streaming && (
            <li className="message assistant" aria-live="polite">
              <p>{stream.text}</p>
            </li>
          )}
        </ol>
        {error && <p role="alert">{error}</p>}
        <form
          onSubmit={(event) => {
            event.preventDefault()
            void send()
          }}
        >
          <label htmlFor="api-key">API key</label>
          <input
            id="api-key"
            type="password"
            autoComplete="off"
            value={apiKey}
            onChange={(event) => {
              setApiKeyValue(event.target.value)
              setApiKey(event.target.value)
            }}
          />
          <label htmlFor="question">Question</label>
          <textarea
            id="question"
            value={question}
            maxLength={2000}
            onChange={(event) => setQuestion(event.target.value)}
          />
          <button type="submit" disabled={stream.streaming || !question.trim()}>
            Send
          </button>
        </form>
      </section>
      <SourcePanel source={source} />
    </div>
  )
}
