# Progress

Update this file after EVERY task. Format: `- [x] P1-T1 short note (model used, date)`

See IMPLEMENTATION_PLAN.md for the task list.

## Done
- [x] P1-T1 pyproject, Settings from .env.example, GET /api/health, one test; build and test pass (Copilot agent, 2026-11-01)
- [x] P1-T2 canned chat API, bounded question validation, source lookup and 404; tests pass (Copilot agent, 2026-11-01)
- [x] P1-T3 React chat UI with citation chips and source panel on the stub; dev.ps1/dev.sh; pinned jsdom@25 and jest-dom@6 for Node 20; test, lint, build pass (Copilot agent, 2026-11-01)
- [x] P2-T1 eight runbooks in corpus/, 150-400 words each with ## headings; no code changes; test and lint pass (Copilot agent, 2026-11-02)
- [x] P2-T2 Markdown chunker (#/##/### split, fence-aware, paragraph split with overlap); table-driven tests; test and lint pass (Copilot agent, 2026-11-02)

- [x] P2-T3 Embedder protocol and FakeEmbedder (sha256 hashed tokens, L2-normalised); 11 tests; test and lint pass (Copilot agent, 2026-11-02)
- [x] P2-T4 VectorStore protocol and LocalJsonStore (dot-product search, JSON save/load); 6 tests; test and lint pass (Copilot agent, 2026-11-02)
- [x] P2-T5 Recursive ingest pipeline and CLI with 16-item batches; 4 tests; scripts/test and scripts/lint pass; indexed 43 corpus chunks (Copilot agent, 2026-11-02)
- [x] P2-T6 BM25 + vector RRF retrieval and POST /api/search; API dependency override tests; 47 Python and 2 web tests, lint pass (Copilot agent, 2026-11-02)
- [x] P3-T1 LLM protocol and FakeLLM with source-based response and word streaming; 9 tests; scripts/test and scripts/lint pass (Copilot agent, 2026-11-02)
- [x] P3-T2 Prompt construction, citation validation, and grounded/refusal pipeline; 10 focused tests; full scripts/test and scripts/lint pass (Copilot agent, 2026-11-03)
- [x] P3-T3 Chat and source endpoints use the RAG pipeline and store via FastAPI dependencies; stub_data.py removed; 66 Python and 2 web tests, lint pass (Copilot agent, 2026-11-04)
- [x] P4-T1 POST /api/chat/stream SSE (token, citations, done) from stream_answer; refusals and uncited answers stream grounded false; 4 tests, 70 Python and 2 web tests, lint pass (Copilot agent, 2026-11-04)
- [x] P4-T2 useChatStream hook (ReadableStream reader, SSE parsing, AbortController on unmount and new question); Chat renders streamed tokens, citation chips, and a No grounded answer badge; 70 Python and 8 web tests, lint and build pass (Copilot agent, 2026-11-04)
- [x] P5-T1 golden set (16 answerable, 4 off-topic) and eval runner; fake-mode hit@4 1.00, citation 1.00, refusal 1.00; FakeEmbedder drops function words and defaults to 4096 dims; 72 Python and 8 web tests, lint pass (Copilot agent, 2026-11-05)
- [x] P5-T2 retrieve and generate spans with cost attributes (prices from settings, default 0); GET /metrics with http_requests_total middleware; prometheus-client installed with approval; 79 Python and 8 web tests, ruff and eslint pass (Copilot agent, 2026-11-05)
- [x] P5-T3 ContentChecker protocol, NoopChecker, AzureContentSafetyChecker (fails closed); chat and stream return 400 when blocked; 14 safety tests, 93 Python and 8 web tests, ruff pass (Copilot agent, 2026-11-05)
- [x] P6-T1 Azure OpenAI chat (complete and SSE stream) and embeddings adapters with shared retry helper (429/5xx, 3 retries, retry-after); 12 respx tests, 105 Python and 8 web tests, ruff pass (Copilot agent, 2026-11-05)
- [x] P6-T2 AzureSearchStore over REST 2024-07-01: index with HNSW vector field, mergeOrUpload in batches of 100, hybrid search (search + vectorQueries) with cosine vector_score; base64url keys; retrieve uses hybrid_search when the store supports it; VECTOR_STORE=azure; 10 respx tests, 115 Python and 8 web tests, ruff pass (Copilot agent, 2026-11-05)
- [x] P6-T3 Container: multi-stage Dockerfile (node:20 web build, python:3.12-slim runtime, non-root user, healthcheck, ingest on first start), .dockerignore, docker-compose.yml on 127.0.0.1:${APP_PORT:-8081}; API serves web/dist at / when present; 117 Python and 8 web tests, ruff and eslint pass. PENDING Docker: docker not installed on this machine, so `docker compose config`, image build and container run are not verified (Copilot agent, 2026-11-05). OPEN for a Docker machine: the agent must run the checks in TASK_LOG P6-T3 and tick only if they pass.
- [x] P6-T4 README demo: 5 offline steps, Azure status note (not runnable end to end yet), `docs/images/chat.png` placeholder, eval results table; verified by running `evals/run.py` (hit@4 1.00, citation 1.00, refusal 1.00), `copilot.ingest corpus/`, and the two demo questions through `/api/chat`; no code changes (Copilot agent, 2026-11-06)

- [x] P6-T5 Final review and re-review: findings 1-11 and R1-R4 fixed and confirmed in code; pytest 140 passed, web 11 passed, ruff check and format clean on touched files; finding 12 (Docker checks) still open under P6-T3 (Copilot agent, 2026-11-07)
- [x] P6-T6 Azure runtime wiring: `providers.py` builders; store and embedder pairing enforced; RAG uses the Azure LLM; `/api/health` reports `remote` for Azure; respx end-to-end tests for chat, search and health; pytest 146 passed, ruff check and format clean (Copilot agent)
- [x] P6-T7 Azure ingest: `copilot.ingest` accepts `VECTOR_STORE=azure` with `EMBEDDINGS_PROVIDER=azure`, creates the index first, then embeds and uploads; mismatched pairs rejected; 4 respx and guard tests in `tests/test_azure_ingest.py`; pytest 150 passed, ruff check and format clean (Copilot agent)

## Current
All code and Docker checks verified (2026-12-25 via DOCKER_BUILDKIT=0). Open: live Azure checkpoint (needs Azure resources and keys).

## Blockers
(none)

## WSL2 verification (2026-12-25)
- Passed in Ubuntu WSL2 (Python 3.12.16): `bash scripts/build.sh`, `bash scripts/test.sh` (150 pytest + 11 web), `bash scripts/lint.sh` (ruff + eslint), `python -m copilot.ingest corpus/` (43 chunks), `python evals/run.py` (hit@4 1.00, citation 1.00, refusal 1.00), `npm audit --omit=dev` in `web/` (0 vulnerabilities).
- V3 doc fix applied: updated `README.md` and `docs/USER_GUIDE.md#run-with-azure` to match P6-T6/P6-T7.
- Blocked: P6-T3 Docker checks (Docker Desktop stopped / not integrated with WSL2).
- Gate B note: existing local `.git` baseline commit `42f6139` uses a personal Gmail author email; amend or replace with GitHub noreply email before pushing.

## Docker verification (2026-12-25)
- Passed: `docker compose config` (`CONFIG_OK`), `DOCKER_BUILDKIT=0 docker compose up --build -d` (`ai-knowledge-copilot:local`, non-root `10001:10001`), `GET http://127.0.0.1:8081/api/health` (`{"status":"ok","index":"ok"}`, HTTP 200), UI served at `/`, `POST /api/chat` (`grounded: true` with citations to `booking-conflicts.md#0`, `#3`), `docker compose down` (volumes preserved).
- Gate B: `gitleaks dir` = **no leaks found**, `gitleaks git` = **no leaks found**, `npm audit --omit=dev` = **0 vulnerabilities**.
- Note: default BuildKit (`# syntax=docker/dockerfile:1`) fails with `x509: certificate signed by unknown authority` from `auth.docker.io` (corporate TLS proxy in Docker BuildKit); classic builder `DOCKER_BUILDKIT=0` succeeds.
