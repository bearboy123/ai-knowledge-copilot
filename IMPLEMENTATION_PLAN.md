# Implementation Plan: AI Knowledge Copilot

Layout: `pyproject.toml`, `src/copilot/{ingest,embeddings,store,retrieval,llm,rag,api,telemetry}`, `tests/`, `corpus/` (sample Markdown runbooks), `evals/`, `web/` (React), `data/` (git-ignored local index).

Task format: id, model, files, done-when. Prompts for each task are in `prompts/tasks.md`.
Model rule: untagged tasks are written for a low-cost model. Only tasks tagged `[HIGH-MODEL]` need a strong model.

## Demo checkpoints
| After | Run | You should see |
|-------|-----|----------------|
| Phase 1 | `scripts/dev.ps1` -> http://localhost:5173 | Chat UI: ask a question, get a canned answer with 2 clickable citations |
| Phase 2 | `python -m copilot.ingest corpus/` then `POST /api/search` | Relevant chunks from the sample runbooks, ranked |
| Phase 3 | UI in fake mode | Real retrieval + FakeLLM answer with valid citations; "I don't know" for off-topic questions |
| Phase 4 | UI, any mode | Answers stream token by token; source panel shows the cited chunk |
| Phase 5 | `python evals/run.py` | Score table: hit@4, citation accuracy, refusal accuracy |
| Phase 6 | `.env` with Azure values, re-ingest | Real Azure OpenAI answers from Azure AI Search; `docker compose up` works |

## Phase 1: Skeleton (visible UI on canned data)
- P1-T1 `pyproject.toml`, settings, FastAPI `/api/health`, one test. `scripts/build` and `scripts/test` pass.
- P1-T2 Stub `POST /api/chat` returning a canned answer with citations; `GET /api/sources/{id}`. Tests.
- P1-T3 React chat UI in `web/` (message list, input, citation chips, source panel) on the stub; `scripts/dev.ps1|sh`. Tests.

## Phase 2: Ingestion and retrieval
- P2-T1 `corpus/`: 8 short sample runbooks (Markdown, public-style content, no employer data).
- P2-T2 Markdown chunker (heading-aware, max chars, overlap). Table-driven tests.
- P2-T3 `Embedder` interface + deterministic `FakeEmbedder` (hashed bag-of-words, normalised). Tests.
- P2-T4 `VectorStore` interface + `LocalJsonStore` (cosine similarity, save/load). Tests.
- P2-T5 Ingest CLI `python -m copilot.ingest <dir>`: read, chunk, embed, store. Test on a temp folder.
- P2-T6 Hybrid retrieval: keyword (BM25) scorer + reciprocal rank fusion with vector results; `POST /api/search`. Tests.

## Phase 3: Grounded answers
- P3-T1 `LLM` interface + scripted `FakeLLM` (template answer that cites the retrieved sources). Tests.
- P3-T2 [HIGH-MODEL] RAG pipeline: prompt builder (untrusted source delimiters), citation parser, relevance threshold refusal, invalid-citation removal. Tests for each rule.
- P3-T3 Replace the stub: `/api/chat` uses the pipeline; UI unchanged. Tests.

## Phase 4: Streaming and UX
- P4-T1 `POST /api/chat/stream` (SSE: `token`, `citations`, `done`). Tests.
- P4-T2 UI streaming hook with abort on unmount; "I don't know" state; source panel loads `/api/sources/{id}`. Tests.

## Phase 5: Quality and observability
- P5-T1 Eval harness: `evals/golden.json` (20 questions: expected source, plus 4 off-topic that must be refused), metrics hit@k, citation accuracy, refusal accuracy; `docs/EVALS.md`. Test runs fake mode.
- P5-T2 OpenTelemetry spans for retrieve/generate with token counts and estimated cost attributes; `GET /metrics` with `http_requests_total` (used by KEDA in project 04). Tests.
- P5-T3 Input safety: length limit, optional Azure AI Content Safety check behind an interface (fails closed when enabled). Tests with respx.

## Phase 6: Azure and release
- P6-T1 Azure OpenAI adapters (chat + embeddings) with retry on 429/5xx. respx tests; no real calls.
- P6-T2 [HIGH-MODEL] `AzureSearchStore`: create index (vector + text fields), upload, hybrid query via REST. respx tests.
- P6-T3 Root `Dockerfile` (node builds `web/`, python serves API + static) and `docker-compose.yml`; Helm values note for project 04. `docker compose config` passes.
- P6-T4 README demo steps, screenshot placeholder, eval results table.
- P6-T5 [HIGH-MODEL] Final review with `prompts/review-prompt.md` (prompt injection via documents, secrets, cost).
- P6-T6 Azure runtime wiring: `providers.py` builds the Azure embedder, LLM and search store from settings; the API uses them when providers are `azure`. respx end-to-end tests.
- P6-T7 Azure ingest: `python -m copilot.ingest` accepts Azure embeddings and Azure AI Search (creates the index first). respx tests.
