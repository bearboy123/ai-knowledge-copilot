# Architecture: AI Knowledge Copilot

```mermaid
flowchart LR
  User[React chat UI] -->|question| API[FastAPI]
  API --> Safety[Input checks / Content Safety]
  API --> RAG[RAG pipeline]
  RAG --> Emb[Embedder: Azure OpenAI or Fake]
  RAG --> Store[Vector store: Azure AI Search or local JSON]
  RAG --> LLM[LLM: Azure OpenAI or FakeLLM]
  Ingest[Ingest CLI] --> Chunk[Markdown chunker] --> Emb
  Ingest --> Store
  Agent[Project 05 agent] -->|/api/search| API
  RAG -.spans, tokens, cost.-> OT[OpenTelemetry]
```

## Flow (answer a question)
1. Validate the question (non-blank, length limit, optional Azure AI Content Safety).
2. Embed the question; run hybrid search: vector similarity plus keyword (BM25) merged with reciprocal rank fusion; keep top `TOP_K`.
3. If the best relevance is below `MIN_RELEVANCE`, answer "I don't know" without calling the LLM.
4. Build the prompt: system rules, then numbered sources wrapped in `<source id="n">...</source>` (untrusted text), then the question.
5. LLM answers with citations like `[1]`. Citations that point to no source are removed; an answer with no valid citation is downgraded to "I don't know".
6. Stream tokens to the UI over Server-Sent Events; return the cited sources with titles and file paths.

## Components
| Component | Path | Responsibility |
|-----------|------|----------------|
| Chunker | `src/copilot/ingest/chunker.py` | Split Markdown by headings, max size, overlap |
| Embedder | `src/copilot/embeddings/` | `Embedder` interface, `FakeEmbedder`, Azure OpenAI adapter |
| Vector store | `src/copilot/store/` | `VectorStore` interface, local JSON store, Azure AI Search store |
| Retrieval | `src/copilot/retrieval/` | Keyword scoring, hybrid merge (RRF) |
| LLM | `src/copilot/llm/` | `LLM` interface, `FakeLLM`, Azure OpenAI adapter |
| RAG pipeline | `src/copilot/rag/` | Prompt building, citation parsing, refusal rule |
| API | `src/copilot/api/` | `/api/chat`, `/api/chat/stream`, `/api/search`, `/api/sources/{id}` |
| Evals | `evals/` | Golden questions, retrieval and answer metrics |

## Design decisions
- **ADR-1 Everything behind small interfaces with fakes:** tests and CI cost nothing and are deterministic.
- **ADR-2 Hybrid search:** keywords catch exact names (error codes, commands); vectors catch paraphrases.
- **ADR-3 Grounded or silent:** refuse below a relevance threshold and drop unsupported citations; a wrong answer costs more than no answer.
- **ADR-4 Retrieved text is untrusted:** delimited, never placed in the system role; instructions inside documents are ignored.
- **ADR-5 Evals in CI:** retrieval hit rate and citation accuracy are tracked with the fake providers; the same harness runs against Azure manually.
- **ADR-6 Search API for agents:** `/api/search` returns sources without generation so project 05 can use runbooks as a tool. The `text` field is untrusted document content: callers must wrap it in delimiters and never place it in a system prompt, as ADR-4 requires.

## Azure AI Search index
`AzureSearchStore` (`src/copilot/store/azure_search.py`) uses REST API `2024-07-01` and creates the index `docs` (name set by `AZURE_SEARCH_INDEX`).

| Field | Type | Notes |
|-------|------|-------|
| `id` | `Edm.String` | Key. Base64url of the chunk id (chunk ids such as `runbooks/disk-full.md#0` contain characters Azure keys do not allow) |
| `path` | `Edm.String` | Filterable |
| `title` | `Edm.String` | Searchable |
| `heading` | `Edm.String` | Searchable |
| `text` | `Edm.String` | Searchable (BM25 side of hybrid search) |
| `vector` | `Collection(Edm.Single)` | Dimensions from the embedder; HNSW profile `hnsw-profile`, cosine metric |

Uploads use `mergeOrUpload` in batches of 100. Hybrid queries send `search` (text) and `vectorQueries` (k = 20) in one request. `vector_score` is the cosine similarity computed from the returned `vector`, because Azure's `@search.score` is a fused RRF score in hybrid mode and is not used for the relevance gate.

## Failure handling
Embedding or search error: 503 with a clear message. LLM error: retry with backoff, then 503. On `/api/chat/stream` the status is already 200 once streaming starts, so an upstream failure ends the stream with an `error` event (`{"detail": "Upstream service unavailable"}`) and no `done` event. Index missing: `/api/health` reports `index: missing`, and chat and source lookups return 503 with a message to run ingestion. The index is loaded once per process, so restart the server after re-ingesting.

## Container and web UI
`Dockerfile` builds the React app with Node 20, then copies `web/dist` into a Python 3.12 image. The API serves that folder at `/` (`mount_web` in `api/static.py`, path from the `web_dist` setting) after the `/api` routes, so API paths take precedence. On start, the container runs ingestion from `corpus/` only if `data/index.json` is missing, then starts uvicorn on port 8080 as a non-root user. `docker-compose.yml` binds the host port to `127.0.0.1` (`APP_PORT`, default 8081). The health check calls `/api/health`.

## Security
Keys only in env. Question length limits. No document upload in the demo (ingestion is an admin CLI). Content Safety is optional and fails closed when enabled but unreachable.

API key: when `API_KEY` is set, `/api/chat`, `/api/chat/stream`, `/api/search`, `/api/sources/{id}` and `/metrics` require an `X-API-Key` header and return 401 otherwise. A scraper for `/metrics` must send the header. The key is compared in constant time. When `API_KEY` is empty (the default for local dev and tests) the check is off. `/api/health` stays open for probes. The web UI has an API key field. The key is kept in `sessionStorage` for the browser tab and sent as `X-API-Key` on chat, stream, and source requests. It is readable by page scripts, so a production deployment needs a proxy or server-side session instead.
