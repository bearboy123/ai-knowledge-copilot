import type { Source } from '../api'

interface SourcePanelProps {
  source: Source | null
}

export function SourcePanel({ source }: SourcePanelProps) {
  return (
    <aside aria-label="Source panel" className="source-panel">
      {source ? (
        <>
          <h2>{source.title}</h2>
          <p className="source-path">{source.path}</p>
          <p>{source.text}</p>
        </>
      ) : (
        <p>Select a citation to see its source.</p>
      )}
    </aside>
  )
}
