# Task Log

Persistent implementation notes and verification results for later review. Append a section after each completed task; keep `PROGRESS.md` as the short status index.

## P2-T2: Markdown Chunker

**Result:** Implemented heading-aware Markdown chunking with character limits and overlap.

**Files:** `src/copilot/ingest/chunker.py`, `src/copilot/ingest/__init__.py`, `tests/test_chunker.py`, `PROGRESS.md`.

**Behavior and decisions:** Recognizes `#` through `###` headings outside fenced code blocks. Heading lines are retained in chunk text; heading metadata excludes the hashes. Text before the first heading has an empty heading. Empty sections are skipped. Long content is split at paragraph boundaries, then at character boundaries if needed; overlap is carried while keeping the result within `max_chars`. The first level-one heading is the title, otherwise the Markdown filename is used. Invalid overlap/size combinations raise `ValueError`.

**Verification:** Tests/lint passed: 17 Python tests, 2 web tests, ruff and eslint clean. A corpus smoke check returned these counts: argo-cd-out-of-sync 5, booking-conflicts 5, deploy-to-kind 6, github-rate-limits 5, incident-severity-levels 6, pipeline-graph-missing-edges 5, postgres-connection-errors 5, rotate-github-token 6.

## P2-T3: Embedder Interface and Fake

**Result:** Added the `Embedder` protocol and deterministic offline `FakeEmbedder`.

**Files:** `src/copilot/embeddings/base.py`, `src/copilot/embeddings/fake.py`, `src/copilot/embeddings/__init__.py`, `tests/test_fake_embedder.py`, `PROGRESS.md`.

**Behavior and decisions:** Text is lowercased and tokenized into Unicode letter runs (digits and underscores separate tokens). Each token's SHA-256 digest selects a bucket; counts are L2-normalized. Empty/tokenless text yields an all-zero vector. Dimensions must be positive. Tokenization is exposed as a shared helper for lexical retrieval.

**Verification:** Tests/lint passed: 28 Python tests, 2 web tests, ruff and eslint clean. Test coverage included determinism, dimensions, unit norm, zero vectors, tokenization, relatedness, protocol shape, and invalid dimensions.

## P2-T4: Local Vector Store

**Result:** Added `StoredChunk`, `SearchHit`, `VectorStore`, and JSON-backed `LocalJsonStore`.

**Files:** `src/copilot/store/base.py`, `src/copilot/store/local.py`, `src/copilot/store/__init__.py`, `tests/test_local_store.py`, `PROGRESS.md`.

**Behavior and decisions:** Upsert replaces an existing chunk in place or appends a new one. Search uses dot product, sorts descending, and returns no results for non-positive `top_k`. JSON persistence creates parent directories and uses a versioned top-level object. `save()`/`load()` are synchronous, consistent with the task's signatures; callers should check the file exists before loading.

**Verification:** Tests/lint passed: 34 Python tests, 2 web tests, ruff and eslint clean. Coverage included replace, order, `top_k`, empty search, persistence round-trip, and unknown IDs.

## P2-T5: Ingest CLI

**Result:** Added recursive Markdown ingestion, batched embedding, local upsert, and `python -m copilot.ingest`.

**Files:** `src/copilot/ingest/pipeline.py`, `src/copilot/ingest/__main__.py`, `tests/test_ingest_pipeline.py`, `PROGRESS.md`.

**Behavior and decisions:** Paths stored in chunk IDs are relative to the input folder and use forward slashes. Files are read in sorted order. Embedding batches contain at most 16 chunks; a result-count mismatch raises `ValueError`. File I/O is sent to `asyncio.to_thread`. The CLI uses `Settings`, `FakeEmbedder`, and `LocalJsonStore`; Azure embedding/search providers are rejected clearly because their adapters are future tasks.

**Verification:** `scripts/test.ps1`: 38 Python and 2 web tests passed. `scripts/lint.ps1`: ruff and eslint passed. `python -m copilot.ingest corpus/` printed `Ingested 43 chunks from corpus`; `data/index.json` was created (93,159 bytes) and reloaded with all 43 chunks.

## P2-T6: Hybrid Retrieval and Search API

**Result:** Added BM25 lexical search, reciprocal-rank fusion, and `POST /api/search`.

**Files:** `src/copilot/embeddings/fake.py`, `src/copilot/retrieval/__init__.py`, `src/copilot/retrieval/keyword.py`, `src/copilot/retrieval/hybrid.py`, `src/copilot/store/base.py`, `src/copilot/store/local.py`, `src/copilot/api/app.py`, `tests/test_hybrid_retrieval.py`, `tests/test_search_api.py`, `PROGRESS.md`.

**Behavior and decisions:** BM25 and fake embeddings share `tokenize()`. BM25 follows the requested `k1=1.5`, `b=0.75`, and IDF formula. Hybrid retrieval takes up to 20 vector results and 20 positive-score keyword results, ranks each from 1, sums `1/(60+rank)`, deduplicates by chunk ID, sorts descending, and returns `top_k`. `SearchHit.vector_score` preserves the vector score, and is zero for keyword-only matches. The API response contains `id`, `title`, `path`, `heading`, `text`, and fused `score`. Empty index returns 503; query and `top_k` are validated. API components are a FastAPI dependency so tests can inject an in-memory index. The default dependency reads the configured local JSON index; unsupported providers return 503.

**Verification:** `scripts/test.ps1`: 47 Python tests and 2 web tests passed. `scripts/lint.ps1`: ruff and eslint passed. Focused retrieval/API tests: 9 passed. The persisted-corpus smoke check returned HTTP 200, 4 results, with `booking-conflicts.md` first for `ERR_BOOKING_409` (score `0.03278688524590164`). One existing Starlette/httpx deprecation warning remains during Python tests; it does not fail tests. Initial test assertion and import-order issues were corrected and the corresponding checks rerun.

**How to verify:** From `07-ai-knowledge-copilot`, run `scripts/test.ps1`, `scripts/lint.ps1`, then `. ..\tools\env.ps1; python -m copilot.ingest corpus/`. Start `scripts/dev.ps1`, open `http://localhost:5173` and the existing chat/citation flow remains unchanged. To call search: `curl -X POST http://localhost:8081/api/search -H "Content-Type: application/json" -d '{"query":"ERR_BOOKING_409"}'`; expect a result from `booking-conflicts.md` near the top.

## P3-T1: LLM Interface and Fake

**Result:** Added the LLM protocol, immutable message/result dataclasses, and deterministic offline `FakeLLM`.

**Files:** `src/copilot/llm/__init__.py`, `src/copilot/llm/base.py`, `src/copilot/llm/fake.py`, `tests/test_fake_llm.py`, `PROGRESS.md`.

**Behavior and decisions:** The fake reads only the last user message, finds source blocks 1 and 2, takes the first sentence from source 1, cites `[1]`, and appends `[2]` when a second source block exists. It returns `I don't know.` without a non-empty source 1. Streaming emits one whitespace-delimited word per string while preserving spaces, so concatenating tokens exactly reconstructs the completion. Token counts are deterministic whitespace-word counts for all message contents and the generated completion; they are illustrative, not provider tokenizer counts.

**Verification:** Focused tests: 9 passed. `scripts/test.ps1`: 56 Python tests and 2 web tests passed. `scripts/lint.ps1`: ruff and eslint passed. Python tests emitted the existing Starlette/httpx deprecation warning only.

**How to verify:** Run `scripts/test.ps1` and `scripts/lint.ps1`. `tests/test_fake_llm.py` covers zero, one and two sources, last-user-message selection, token counts, protocol shape, and exact stream reconstruction. The fake is not wired into the chat API until P3-T3.

## P3-T2: RAG Pipeline Rules

**Result:** Added injection-aware message construction, citation validation, and a grounded answer pipeline with refusal behavior.

**Files:** `src/copilot/rag/__init__.py`, `src/copilot/rag/prompt.py`, `src/copilot/rag/citations.py`, `src/copilot/rag/pipeline.py`, `tests/test_rag.py`, `PROGRESS.md`.

**Behavior and decisions:** `build_messages()` places rules in the system role and numbered sources plus the question in the user role. Source text is HTML-escaped so embedded markup cannot close its source boundary; titles are escaped for quoted attributes. `parse_citations()` removes numeric references outside the available 1-based range and returns unique valid IDs in first-seen order while preserving valid citation text. `AnswerDependencies` carries embedder, store, LLM, `top_k`, and `min_relevance` (default 0.2). The pipeline refuses without LLM generation if there are no hits or the best `vector_score` is below threshold. It also refuses if generation has no valid citation, retaining the generation usage in that case. Refusal output is `I don't know.`, ungrounded, with no citations.

**Verification:** Focused RAG tests: 10 passed before and after the final citation-parser cleanup. `scripts/test.ps1`: 66 Python tests and 2 web tests passed. `scripts/lint.ps1`: ruff and eslint passed, including after the final cleanup. The Python suite emitted the existing Starlette/httpx deprecation warning only.

**How to verify:** Run `scripts/test.ps1` and `scripts/lint.ps1`. `tests/test_rag.py` covers source placement, prompt-injection text isolation, title escaping, out-of-range citation removal, no-hit and low-relevance short-circuiting, valid citation mapping, and refusal when generation has no valid citation. The API still uses the stub until P3-T3.

## P3-T3: Wire the Pipeline into the API

**Result:** `POST /api/chat` and `GET /api/sources/{id}` now run on the RAG pipeline and local store, built from `Settings` through FastAPI dependencies.

**Files:** `src/copilot/api/app.py`, `tests/test_chat.py`, `src/copilot/api/stub_data.py` (deleted), `PROGRESS.md`, `TASK_LOG.md`.

**Behavior and decisions:** `get_rag_dependencies()` returns fake embedder, fake LLM and `LocalJsonStore` by default; `get_search_components()` serves `/api/search`. Tests override `get_rag_dependencies` with an in-memory index. `stub_data.py` had no importers, so it was deleted. Source IDs are path-encoded (`corpus%2Fbooking-conflicts.md%230`) and unknown IDs return 404. The web client (`web/src/api.ts`) is unchanged and still encodes source IDs.

**Verification:** `scripts/test.ps1`: 66 Python tests and 2 web tests passed. `scripts/lint.ps1`: ruff and eslint passed. One existing Starlette/httpx deprecation warning remains; it does not fail tests.

**How to verify:** From `07-ai-knowledge-copilot`, run `scripts/test.ps1` and `scripts/lint.ps1`. Start `scripts/dev.ps1`, open `http://localhost:5173`, ask a question about booking conflicts, and click a citation chip to open the source panel. API check: `curl -X POST http://localhost:8081/api/chat -H "Content-Type: application/json" -d '{"question":"How do I check overlapping reservations?"}'`; expect an answer with `[n]` citations and `grounded: true`.

## P4-T1: Streaming Endpoint

**Result:** Added `POST /api/chat/stream`, which streams Server-Sent Events: `token` events, then `citations`, then `done`.

**Files:** `src/copilot/rag/pipeline.py`, `src/copilot/api/app.py`, `tests/test_chat_stream.py`, `PROGRESS.md`, `TASK_LOG.md`.

**Behavior and decisions:** `stream_answer()` in the pipeline runs retrieval and the relevance check first. Below the threshold it streams `I don't know.` without calling the LLM. Otherwise it forwards each `LLM.stream` chunk as a `token` event, validates citations on the full text, and emits `citations` with `grounded`. Because tokens are sent before validation, an uncited answer streams its raw text with `grounded: false` and empty citations; the UI should show the "No grounded answer" badge. `answer()` shares the same relevance check and citation builder, so `/api/chat` behaviour is unchanged. Each event is `event: <name>` plus `data: <json>`; `done` carries `{}`.

**Verification:** Test first: 4 new tests failed with 404 or parse errors before implementation. After implementation, `scripts/test.ps1`: 70 Python tests and 2 web tests passed. `scripts/lint.ps1`: ruff and eslint passed. The web UI and `/api/chat` tests are unchanged.

**How to verify:** From `07-ai-knowledge-copilot`, run `scripts\test.ps1` and `scripts\lint.ps1`. With `scripts\dev.ps1` running, stream an answer: `curl -N -X POST http://localhost:8081/api/chat/stream -H "Content-Type: application/json" -d '{"question":"How do I check overlapping reservations?"}'`; expect several `event: token` lines, then `event: citations` with `"grounded":true`, then `event: done`. Ask an off-topic question such as `What is the capital of France?`; expect `I don't know.` and `"grounded":false`.

## P4-T2: Streaming UI

**Result:** The chat UI now streams answers from `POST /api/chat/stream`. Tokens appear as they arrive, and citation chips and the source panel work as before.

**Files:** `web/src/hooks/useChatStream.ts` (new), `web/src/hooks/useChatStream.test.ts` (new), `web/src/components/Chat.tsx`, `web/src/components/Chat.test.tsx`, `PROGRESS.md`, `TASK_LOG.md`.

**Behavior and decisions:** `useChatStream()` returns `text`, `citations`, `grounded`, `streaming`, `error`, and `ask(question)`. `ask` aborts any in-flight request, reads the response body with a `ReadableStream` reader, buffers partial chunks, and splits events on a blank line. `token` events append text and `citations` events set citations and `grounded`. `ask` resolves with the final result, or `null` when aborted or failed. An effect aborts the request on unmount. `Chat` shows the pending text while streaming, then commits the assistant message with its citations. Messages with `grounded: false` show a `badge` span labelled `No grounded answer`. No CSS was added for the badge, so it is currently unstyled text. The `chat()` client in `api.ts` is no longer used by the UI and is kept for now.

**Verification:** Test first: the hook suite failed to load (module missing) and the 3 Chat tests failed (the component still called `/api/chat`). After implementation, `scripts/test.ps1`: 70 Python tests and 8 web tests passed. `scripts/lint.ps1`: ruff and eslint passed. `npm run build` in `web` (`tsc -b` and Vite build) passed.

**How to verify:** From `07-ai-knowledge-copilot`, run `scripts\dev.ps1`, open `http://localhost:5173`, and ask about booking conflicts. Watch the answer stream in, then click a citation chip to open the source panel. Ask `What is the capital of France?`; expect `I don't know.` with the `No grounded answer` label and no chips. API check: `curl -N -X POST http://localhost:8081/api/chat/stream -H "Content-Type: application/json" -d '{"question":"How do I check overlapping reservations?"}'`.

## P5-T1: Eval harness

**Result:** `evals/golden.json` has 20 items: 16 answerable questions (two per runbook, each with `expected_paths`) and 4 off-topic questions with `expect_refusal: true`. `evals/run.py` builds an in-memory index from `corpus/` with fake providers and prints a table with hit@4, citation accuracy, and refusal accuracy. It exits 1 when the gates fail. Results: hit@4 1.00, citation accuracy 1.00, refusal accuracy 1.00.

**Files:** `evals/golden.json` (new), `evals/run.py` (new), `tests/test_evals.py` (new), `docs/EVALS.md` (new), `src/copilot/embeddings/fake.py` (changed), `PROGRESS.md`, `TASK_LOG.md`, `../BUILD_PLAN.md`.

**Behavior and decisions:** Test first: both eval tests failed (missing `evals/run.py`). The first run with the existing fake embedder gave refusal accuracy 0.25. Two root causes, both in `FakeEmbedder`. First, function words such as "the", "is", and "of" were counted, so unrelated questions scored above the 0.2 relevance floor. Fix: a stopword set is skipped when building vectors only; BM25 still uses every token. Second, 256 hash buckets collide often enough that a short unrelated query could still clear 0.2. Fix: the default dimension is now 4096. No saved index existed, so no rebuild was needed. The off-topic questions were kept as first written; the gate was not loosened. `--provider azure` exits with a message because the Azure adapters arrive in P6-T1.

**Verification:** `pytest tests/test_evals.py` failed before implementation, then passed (2 tests). `scripts/test.ps1`: 72 Python tests and 8 web tests passed. `scripts/lint.ps1`: ruff and eslint passed.

**How to verify:** From `07-ai-knowledge-copilot`, run `python evals/run.py`; expect a 20-row markdown table, `hit@4: 1.00`, `citation accuracy: 1.00`, `refusal accuracy: 1.00`, and exit code 0. Then run `scripts\test.ps1`. Details and known limits are in `docs/EVALS.md`.

## P5-T2: Tracing and Cost

**Result:** `answer()` wraps retrieval in a `retrieve` span (`retrieval.top_k`, `retrieval.best_score`) and the LLM call in a `generate` span (`llm.prompt_tokens`, `llm.completion_tokens`, `llm.estimated_cost_usd`). Prices come from `LLM_PROMPT_PRICE_PER_1K_USD` and `LLM_COMPLETION_PRICE_PER_1K_USD` (default 0). `GET /metrics` exposes `http_requests_total{app="copilot",route,status}` through an ASGI middleware. The route label is the route template, and unknown paths use `unmatched`, so labels stay bounded.

**Files:** `src/copilot/telemetry/tracing.py` (new), `src/copilot/telemetry/metrics.py` (new), `src/copilot/telemetry/__init__.py` (new), `src/copilot/rag/pipeline.py` (changed), `src/copilot/config.py` (changed), `src/copilot/api/app.py` (changed), `pyproject.toml` (added `prometheus-client>=0.20`), `tests/test_tracing.py` (new), `tests/test_metrics.py` (new), `PROGRESS.md`, `TASK_LOG.md`, `../BUILD_PLAN.md`.

**Behavior and decisions:** Tests came first. The tracing tests failed on the missing `tracer` argument and the missing price settings. The metrics tests returned 404 because `/metrics` did not exist. `prometheus-client` was not installed; you approved `pip install` into the portable Python, and it installed as 0.26.0. Spans go to whatever tracer is passed in `AnswerDependencies.tracer`, and fall back to the global OpenTelemetry tracer, which is a no-op until a provider is configured. The streaming path (`stream_answer`) records only the `retrieve` span, because token counts are not available from the stream. Cost is `(prompt * prompt_price + completion * completion_price) / 1000`.

**Verification:** Tracing tests: 5 failed before implementation, then 5 passed. Metrics tests: 2 failed before the dependency and route existed. `scripts/test.ps1`: 79 Python tests and 8 web tests passed. `ruff check .` passed. `npm run lint` passed.

**How to verify:** From `07-ai-knowledge-copilot`, start the API with `python -m uvicorn copilot.api.app:app --port 8081`. In another terminal, run `Invoke-WebRequest http://localhost:8081/api/health` and then `(Invoke-WebRequest http://localhost:8081/metrics).Content`. The output should include `http_requests_total{app="copilot",route="/api/health",status="200"}`. Then run `python -m pytest tests/test_tracing.py -q`; expect 5 passed.

## P5-T3: Input Safety

**Result:** `src/copilot/safety.py` defines a `ContentChecker` protocol (`async check(text) -> bool`, True means allowed), `NoopChecker`, and `AzureContentSafetyChecker`. The Azure checker posts to `{endpoint}/contentsafety/text:analyze?api-version=2024-09-01` with the `Ocp-Apim-Subscription-Key` header, and blocks when any category severity is 4 or higher. `build_content_checker` uses the Azure checker only when `CONTENT_SAFETY_ENDPOINT` is set; otherwise it returns `NoopChecker`. `POST /api/chat` and `POST /api/chat/stream` return 400 with the generic detail `Question could not be processed.` when blocked. The 2000-character question limit was already enforced by `ChatRequest`.

**Files:** `src/copilot/safety.py` (new), `src/copilot/api/app.py` (changed), `tests/test_safety.py` (new), `PROGRESS.md`, `TASK_LOG.md`, `../BUILD_PLAN.md`.

**Behavior and decisions:** The checker fails closed. Any transport error, non-2xx status, timeout, malformed JSON, missing `categoriesAnalysis`, or empty category list returns blocked. I also applied the check to `/api/chat/stream`, which the task did not name, so the streaming endpoint cannot bypass it. The check runs before the RAG pipeline, so blocked questions never reach retrieval or the LLM.

**Verification:** `tests/test_safety.py` failed on the missing module and dependency before implementation. After implementation it passed (14 tests, including the severity boundary at 3 and 4, service error, unreachable service, and malformed payload). `scripts/test.ps1`: 93 Python tests and 8 web tests passed. `ruff check .` passed.

**How to verify:** From `07-ai-knowledge-copilot`, run `python -m pytest tests/test_safety.py -v`; expect 14 passed. To see the endpoint block a question with no Azure service, run `python -m uvicorn copilot.api.app:app --port 8081` and then `Invoke-RestMethod -Method Post -Uri http://localhost:8081/api/chat -ContentType application/json -Body '{"question":"hello"}'`. With no content safety endpoint set, the default is `NoopChecker` and the request returns 200.

## P6-T1: Azure OpenAI Adapters

**Result:** `AzureOpenAILLM` (`src/copilot/llm/azure_openai.py`) calls the chat completions REST API with the `api-key` header and `api-version` parameter. `complete` returns text and token usage. `stream` yields content deltas from SSE `data:` lines and stops at `[DONE]`. `AzureOpenAIEmbedder` (`src/copilot/embeddings/azure_openai.py`) calls the embeddings REST API in batches of 16, keeps input order, and raises `ValueError` when the count or vector length does not match. Both use `send_with_retry` from `src/copilot/http_retry.py`, which retries 429 and 5xx up to 3 times with exponential backoff (1, 2, 4 s) and honours a numeric `retry-after` header. The `sleep` function is injectable, so tests do not wait.

**Files:** `src/copilot/http_retry.py` (new), `src/copilot/llm/azure_openai.py` (new), `src/copilot/embeddings/azure_openai.py` (new), `tests/test_azure_llm.py` (new), `tests/test_azure_embeddings.py` (new), `PROGRESS.md`, `TASK_LOG.md`, `../BUILD_PLAN.md`.

**Behavior and decisions:** Tests came first. Both test files failed with `ModuleNotFoundError` for the adapter modules. The 400 response is not retried. Streaming token counts are not available, so the stream path has no token usage. The adapters are not wired into `_default_rag_dependencies`; the azure providers still return 503 until the wiring task.

**Verification:** Adapter tests: 2 collection errors before implementation, then 12 passed. `scripts/test.ps1`: 105 Python tests and 8 web tests passed. `ruff check .` passed. The new files pass `ruff format --check`.

**How to verify:** From `07-ai-knowledge-copilot`, run `python -m pytest tests/test_azure_llm.py tests/test_azure_embeddings.py -v`; expect 12 passed. No real Azure call is made.

## P6-T2: Azure AI Search Store

**Result:** `AzureSearchStore` (`src/copilot/store/azure_search.py`) implements `ensure_index(dimensions)` (PUT index with `id`, `path`, `title`, `heading`, `text`, and an HNSW `vector` field), `upsert` (`mergeOrUpload` in batches of 100, raises `RuntimeError` when a document status is false), `hybrid_search` (one request with `search` and `vectorQueries`), `vector_search`, `get` (404 returns None), and `all_chunks` (pages of 1000). Each request goes through `send_with_retry` with an injectable `sleep`. `HybridSearchStore` is a runtime-checkable protocol in `store/base.py`. `retrieve` calls `hybrid_search` when the store implements it, and otherwise keeps the BM25 path. `config.py` now accepts `VECTOR_STORE=azure` (was `azure-search`), matching the spec and USER_GUIDE.

**Files:** `src/copilot/store/azure_search.py` (new), `tests/test_azure_search.py` (new), `src/copilot/store/base.py`, `src/copilot/retrieval/hybrid.py`, `src/copilot/config.py`, `docs/ARCHITECTURE.md`, `PROGRESS.md`, `TASK_LOG.md`, `../BUILD_PLAN.md`.

**Behavior and decisions:** Chunk ids contain `/`, `.` and `#`, which Azure document keys do not allow, so the store uses base64url of the chunk id as the key and decodes it on read. `vector_score` is cosine similarity computed from the returned vector, because Azure's `@search.score` is an RRF score in hybrid mode and cannot be compared with the relevance threshold. The test for a missing document was fixed to mock the encoded key. The azure providers are still not wired into `_default_rag_dependencies`, so the app still returns 503 for them until the wiring task.

**Risk:** `MIN_RELEVANCE = 0.2` was tuned with `FakeEmbedder`. Real Azure embedding cosine values differ, so the refusal threshold needs an eval run against Azure before the demo.

**Verification:** Azure search tests: 1 collection error before implementation (`ModuleNotFoundError`), then 10 passed after. Full suite: 115 Python tests and 8 web tests passed. `ruff check .` passed. The changed and new files pass `ruff format --check`.

**How to verify:** From `07-ai-knowledge-copilot`, run `python -m pytest tests/test_azure_search.py -v`; expect 10 passed. No real Azure call is made.

## P6-T3: Container

**Result:** The API serves the built web UI at `/` when `web/dist` exists, and the API routes are unchanged. The container image has a web build stage, a Python runtime stage, a non-root user, a healthcheck, and ingestion on first start when `data/index.json` is missing.

**Files:** `src/copilot/api/static.py` (new), `tests/test_static.py` (new), `src/copilot/api/app.py` (changed), `src/copilot/config.py` (added `web_dist`), `src/copilot/telemetry/metrics.py` (changed), `Dockerfile` (new), `.dockerignore` (new), `docker-compose.yml` (new), `docs/USER_GUIDE.md` (added "Run in a container" and "Deploy on project 04"), `PROGRESS.md`, `TASK_LOG.md`, `../BUILD_PLAN.md`.

**Behavior and decisions:** `mount_web()` returns False if the directory is missing, so tests and offline dev without a build are unaffected. Otherwise it mounts `StaticFiles(html=True)` at `/`. The mount is added after all API routes, so `/api/*` and `/metrics` still match first. A root mount matches every path, which broke the `unmatched` metrics label (every request was labelled `/`). `_route_template` now skips `Mount` routes, which keeps unknown and static paths under `unmatched`. The compose port binds to `127.0.0.1` only. Compose uses `env_file` with `required: false` (needs Compose v2.24+).

**Verification:** Test first: `tests/test_static.py` failed with `ModuleNotFoundError: copilot.api.static`. After implementation, both tests passed. The full suite then failed `test_unknown_paths_are_counted_under_unmatched_route` until the Mount skip was added. Now `python -m pytest -q` gives 117 Python tests passed, and `npm test` in `web` gives 8 web tests passed. `ruff check .` passed; `ruff format --check` passed on the touched files; `npm run lint` passed; `npm run build` passed and produced `web/dist`. With `web/dist` present, `GET /` returns 200 `text/html`, `/api/health` returns ok, and an unknown path returns 404.

**Not verified (no Docker on this machine):** `docker compose config`, `docker compose build`, the container run, the healthcheck, and the compose YAML parse (no YAML parser is installed locally). P6-T3 stays unticked in PROGRESS until these pass on a Docker machine.

**How to verify on a Docker machine:** From `07-ai-knowledge-copilot`, run `docker compose config` (expect no errors), then `docker compose up -d --build`, then `curl http://127.0.0.1:8081/api/health` (expect `{"status":"ok", ...}`) and open `http://127.0.0.1:8081` for the UI. Run `docker compose down` when finished. Tick P6-T3 in PROGRESS only after these pass.

**Status: OPEN.** Deferred by the user because Docker is not installed. The agent must run these checks on a Docker machine before P6-T3 is ticked.

## P6-T4: README Demo

**Result:** `README.md` has a Demo section with five offline steps (ask the booking question, see citations, ask the off-topic question and see "I don't know."), a screenshot placeholder at `docs/images/chat.png` (not captured), an Azure status note, and an eval results table with the three gate metrics. No code changed.

**Files:** `README.md`, `PROGRESS.md`, `TASK_LOG.md`, `../BUILD_PLAN.md`.

**Behavior and decisions:** The Azure section says plainly that it is not runnable end to end. The ingest CLI rejects `VECTOR_STORE=azure`, and the app returns 503 for Azure providers, so the demo does not claim an Azure path works. The eval table uses the three gate metrics only; per-question rows stay in `docs/EVALS.md`. The README says the fake numbers measure lexical overlap.

**Verification:** `python evals/run.py` (exit 0): hit@4 1.00, citation accuracy 1.00, refusal accuracy 1.00. `python -m copilot.ingest corpus/` printed `Ingested 43 chunks from corpus` (exit 0). `POST /api/chat` with "How do I fix a booking conflict error?" returned `grounded: true` with citations to `booking-conflicts.md`. "What is the capital of France?" returned `I don't know.` with `grounded: false`. The PowerShell wrapper reported a non-zero exit only because httpx printed a deprecation warning on stderr; the Python output was correct.

**Known gap:** `docs/images/chat.png` does not exist yet. The README calls it a placeholder.

## P6-T5: Final Review

**Result:** FIX-FIRST. Review run with `prompts/review-prompt.md` (read-only, no code changed). P6-T5 is left unticked until the findings below are fixed and re-reviewed.

**Files read:** `docs/ARCHITECTURE.md`, `rag/pipeline.py`, `rag/prompt.py`, `rag/citations.py`, `retrieval/hybrid.py`, `api/app.py`, `safety.py`, `config.py`, `http_retry.py`, `llm/azure_openai.py`, `embeddings/azure_openai.py`, `store/azure_search.py`, `pyproject.toml`, `.env.example`, `.gitignore`, `web/src/components/Chat.tsx`, `web/src/hooks/useChatStream.ts`, `tests/test_chat_stream.py`.

**Findings (most severe first):**

1. HIGH. `rag/pipeline.py` L112 (`stream_answer`) yields each raw token before citations are checked at L114. This breaks ADR-3 (grounded or silent): an uncited answer reaches the client as text, and out-of-range `[n]` markers are streamed unstripped. `tests/test_chat_stream.py` L116 asserts this behaviour, so the test needs to change too. Fix: buffer tokens, run `parse_citations` on the full text, then emit one `token` event with the cleaned text, or `I don't know.` when there are no valid citations. Test: an uncited stream emits no model text.
2. HIGH (cost). `llm/azure_openai.py` L80 (`_body`) sends no `max_tokens`, so completion length and cost are unbounded. Fix: add `max_tokens` to `_body` from a new setting `LLM_MAX_TOKENS` (default 500), and add it to `.env.example`.
3. HIGH (cost, exposure). `api/app.py` has no authentication or rate limit on `/api/chat`, `/api/chat/stream`, or `/api/search`, and `/metrics` is public (L98-99). This is acceptable only on localhost. Fix before project 04 exposes it: add an API-key dependency or an ingress rate limit, and keep `/metrics` off public routes. Record this in the ARCHITECTURE Security section.
4. MEDIUM (cost). `api/app.py` L34 `SearchRequest.query` has no `max_length`, so each call can drive an embedding request of any size. L35 `top_k` has `ge=1` but no upper bound. Fix: `query: str = Field(min_length=1, max_length=2000)` and `top_k: int = Field(default=4, ge=1, le=20)`, with tests for both.
5. MEDIUM (contract). No exception handler exists in `api/app.py`. Embedding, search, or LLM `httpx` errors become 500 responses. ARCHITECTURE "Failure handling" promises 503. Fix: `@app.exception_handler(httpx.HTTPError)` returns 503 with a generic detail. Test with a fake LLM that raises `httpx.ConnectError`.
6. MEDIUM (contract). With no index file, `_default_rag_dependencies` (L54-64) returns an empty store, so chat answers 200 "I don't know." instead of the documented 503 with an ingest hint. `/api/health` (L94) reports only `status`, not `index`. Also, the index loads once, so a re-ingest needs a server restart. Fix: raise 503 when `local_index_path` is missing; add `index: ok|missing` to health; document the restart.
7. MEDIUM (reliability). `http_retry.py` L38 accepts any `retry-after` value, so a large header can hold a request for hours. Fix: `min(max(0.0, float(header)), MAX_RETRY_AFTER_SECONDS)` with `MAX_RETRY_AFTER_SECONDS = 10.0`, and a test.
8. LOW. `config.py` L36 `max_question_chars` is unused. `ChatRequest` hard-codes 2000 (`api/app.py` L30) and the web textarea hard-codes `maxLength={2000}`. Fix: remove the setting and its `.env.example` line, or wire it up.
9. LOW. `ChatRequest` (`api/app.py` L30) accepts a whitespace-only question. Fix: a `field_validator` that strips the text and rejects an empty result.
10. LOW (docs drift). ARCHITECTURE Flow step 1 mentions a "blocklist" that does not exist. ARCHITECTURE does not describe the container or the static mount. USER_GUIDE "Run with Azure" step 3 says ingest creates the index, but ingest rejects `VECTOR_STORE=azure`. Fix each text.
11. LOW (indirect injection). `/api/search` returns untrusted chunk text to project 05. Fix: note in ARCHITECTURE ADR-6 that callers must treat `text` as untrusted data and wrap it in delimiters.
12. INFO. Dockerfile and `docker-compose.yml` are unverified (no Docker). P6-T3 stays unticked.

**Checked and OK:** Source text is HTML-escaped and placed only in the user role (`rag/prompt.py`), and the system rules say to ignore instructions in sources. Citation parsing drops out-of-range IDs (`rag/citations.py`). The web UI renders answers as React text, with no `dangerouslySetInnerHTML`. Content Safety fails closed (`safety.py`). Keys are `SecretStr` and `.env` is ignored. The Azure search key encoding is correct. `pyproject.toml` includes `prometheus-client` and the Dockerfile dependencies. Scripts and the compose port bind to `127.0.0.1`.

**Verdict:** FIX-FIRST. Items 1 to 3 should be fixed before the project is called done. Items 4 to 7 come next. One fix per turn, with tests first.

## P6-T5 fixes

**Finding 1 (stream leak): done.** `stream_answer` in `rag/pipeline.py` now buffers the full LLM output, validates citations, then emits one `token` event with the cleaned text, or `I don't know.` when there is no valid citation. Tests in `tests/test_chat_stream.py`: uncited text is not emitted (updated from the old assertion), and out-of-range `[n]` markers are removed (new). Trade-off: the web UI no longer shows partial text while streaming; the answer appears all at once. Result: pytest 118 passed, ruff check passed, ruff format clean (applied to `pipeline.py`, which was missing a final newline).

**Finding 2 (completion cost): done.** `AzureOpenAILLM` in `llm/azure_openai.py` now takes `max_tokens` (default 500) and sends it in both `complete` and `stream` bodies. The setting `LLM_MAX_TOKENS` (default 500, `ge=1`) is in `config.py` and `.env.example`. Tests in `tests/test_azure_llm.py`: the body includes `max_tokens`, and a configured value is honoured (new). Result: pytest 119 passed, ruff check passed, format clean. Note: the Azure LLM is still not constructed in `api/app.py` (non-fake providers return 503), so the setting takes effect once that wiring lands.

**Finding 3 (API key): done.** `Settings.api_key` (`SecretStr`, default empty) in `config.py`, and `.env.example` has `API_KEY=`. In `api/app.py`, `require_api_key` checks the `X-API-Key` header with `secrets.compare_digest` and returns 401 on a missing or wrong key. It guards `/api/chat`, `/api/chat/stream`, `/api/search`, and `/api/sources/{id}`. `/api/health` and `/metrics` stay open. An empty `API_KEY` disables the check (local dev and existing tests). Tests in `tests/test_api_key.py` (8, new). Result: pytest 127 passed, ruff check passed, format clean. Consequence: the web UI does not send the key, so with `API_KEY` set it gets 401 until a proxy or login step is built. ARCHITECTURE Security section updated.

**Finding 4 (search limits): done.** `SearchRequest` in `api/app.py` now has `query` `max_length=2000` and `top_k` `le=20`. Tests in `tests/test_search_api.py` (4 new): a 2001-character query gets 422, a 2000-character query is accepted, `top_k` 21 gets 422, `top_k` 20 is accepted. Red first (2 failed as expected). Result: pytest 131 passed, ruff check passed, format clean.

**Finding 5 (error detail leak): done.** `api/app.py` has an exception handler for `httpx.HTTPError` that returns 503 with the generic detail `Upstream service unavailable`, so no upstream host or message reaches the client. Test in `tests/test_chat.py` (new): a fake LLM raising `httpx.ConnectError` gets 503, the exact detail, and no upstream host in the body. Red first (the raw error propagated). Result: pytest 132 passed, ruff check passed, format clean (`tests/test_chat.py` was reformatted by `ruff format`). Limit: the handler does not cover `/api/chat/stream`. Once the stream has started, the status is already 200, so a failure there ends the stream without a clean error event. Handling that needs an error event in `stream_answer`, which is not built yet.

**Finding 6 (missing index): done.** `_default_rag_dependencies` in `api/app.py` now raises 503 with `Search index is missing; run ingestion and restart the server` when the local index file is absent, instead of answering from an empty store. `/api/health` returns `index: ok` or `index: missing`. Tests in `tests/test_index_missing.py` (3, new): chat returns 503, health reports missing, health reports ok when the file exists. Red first (3 failed). `tests/test_health.py` was updated to the new health payload (`status` ok and `index` in ok or missing); its old exact-match assertion was the contract that changed. Docs: ARCHITECTURE failure handling now says the index loads once per process, so restart after re-ingest. Result: pytest 135 passed, ruff check passed, format clean.

**Finding 7 (retry-after cap): done.** `src/copilot/http_retry.py` caps the `retry-after` delay at `MAX_RETRY_AFTER_SECONDS = 10.0`, so a large header can no longer stall a request. Test in `tests/test_http_retry.py` (new): a 429 with `retry-after: 3600` is retried after 10 seconds. Red first (the delay used was 3600). Result: pytest 136 passed, ruff check passed, format clean.

**Finding 8 (unused setting): done.** Removed `max_question_chars` from `config.py` and its line from `.env.example`. Nothing read it: the 2000 limit stays on `ChatRequest` and the web textarea. Test in `tests/test_config.py` (new): the field is not in `Settings.model_fields`. Red first (the field existed). Result: pytest 137 passed, ruff check passed, format clean.

**Finding 9 (blank question): done.** `ChatRequest` in `api/app.py` has a `field_validator` that strips the question and rejects a blank result with 422. Test in `tests/test_chat.py`: a whitespace-only question gets 422. Red first (it returned 200). Result: pytest 138 passed, ruff check passed, format clean.

**Finding 10 (docs drift): done.** Three doc fixes, checked against the code first. (a) `docs/ARCHITECTURE.md` flow step 1: "blocklist" replaced with "non-blank, length limit"; no blocklist exists in `src`. (b) `docs/ARCHITECTURE.md`: new "Container and web UI" section covering the Dockerfile, the static mount (`mount_web`, `web_dist`), ingest-on-start, port binding and the health check. (c) `docs/USER_GUIDE.md` "Run with Azure": marked not runnable yet, because the API returns 503 for non-fake providers and ingest rejects `azure`; step 3 corrected. Extra fix in the same file: the health example said `"index": "ready"`, but the code returns `"ok"`. Red first: grep showed the stale "blocklist", "ready" and step 3 text. Green: grep clean. Docs only; pytest 138 passed, ruff check passed.

**Finding 11 (indirect injection): done.** `docs/ARCHITECTURE.md` ADR-6 now says the `text` field of `/api/search` is untrusted document content. Callers must wrap it in delimiters and never place it in a system prompt, as ADR-4 requires. Checked first: `api/app.py` returns `text` from `hit.chunk.text`. Red first: grep for "untrusted" in the ADR-6 line found nothing. Green: grep matches the ADR-6 line. Docs only. Result: pytest 138 passed, ruff check passed.

**Finding 12 (Docker check): DEFERRED, OPEN.** Docker is not installed on this machine, so the user chose to skip it for now. Not verified. Open action for the agent on a Docker machine: run the P6-T3 checks (`docker compose config`, `docker compose up -d --build`, `curl http://127.0.0.1:8081/api/health`), then tick P6-T3 in PROGRESS only if they pass.

## P6-T5 re-review

**Result:** FIX-FIRST. P6-T5 stays unticked. Findings 1, 2, 4, 6 to 11 are confirmed fixed in code. Findings 3 and 5 are only partly fixed. Finding 12 is open.

**Re-review findings:**

R1 (MEDIUM, partial finding 3). `api/app.py` L137 (`/metrics`) has no `require_api_key` dependency, so metrics stay public. Fix: add the dependency to `/metrics` with a red test. Localhost only is the current design, so this is for project 04.

R2 (MEDIUM, partial finding 5). `/api/chat/stream` has no error event. A failure after streaming starts ends the stream with no clean signal. Fix: `stream_answer` yields one `error` event with a generic message, with a test. Needs a design choice on the event shape first.

R3 (BLOCKED, user decision). The web UI never sends `X-API-Key` (no match in `web/src`). With `API_KEY` set, the UI gets 401. Options: a same-origin proxy that adds the key, or a login step.

Finding 3 also asked for a rate limit or ingress limit. The app has none. This belongs to the project 04 ingress, not code.

**R1 (metrics auth): done.** `api/app.py` `/metrics` now has `dependencies=[Depends(require_api_key)]`. Red first: `tests/test_api_key.py` `test_metrics_requires_key` failed (401 expected, got 200). The old test `test_health_and_metrics_stay_open` asserted the old open contract, so it was split into `test_health_stays_open` and `test_metrics_requires_key`. This is a deliberate contract change. Docs: ARCHITECTURE Security paragraph now lists `/metrics` as keyed, and `/api/health` as the only open route. Result: pytest 139 passed, ruff check passed. `ruff format --check` is clean for both touched files. 17 other files in `src` and `tests` are not formatted; they are outside this change and were not touched.

**R2 (stream error event): done.** `api/app.py` `_sse_events` catches `httpx.HTTPError`, yields `error` with `{"detail": "Upstream service unavailable"}`, then returns without `done`. Chosen shape: same detail as the 503 handler, no `done` after `error`, no upstream text leaked. Red first: `tests/test_chat_stream.py` `test_stream_upstream_failure_sends_error_event` failed with `RuntimeError: Caught handled exception, but response already started.` Green: pytest 140 passed, ruff check passed, `ruff format --check` clean on `app.py`, `pipeline.py`, `test_chat_stream.py`. Docs: ARCHITECTURE failure-handling paragraph and USER_GUIDE stream bullet now describe the `error` event.

**R3 (web UI key): done.** The user asked for the suitable option. Chose a key field in the chat UI, not a proxy: the container serves the UI from the same origin with no proxy, so a proxy would need a new server. `web/src/apiKey.ts` stores the key in `sessionStorage` and builds `X-API-Key`. `api.ts` (chat, sources), and `useChatStream.ts` (stream) send it. The header is omitted when the field is empty, so local dev is unchanged. Red first: `useChatStream.test.ts` header test failed (`expected null to be "test-key-123"`), and `Chat.test.tsx` failed (no label "API key"). Green: web `npm test` 10 passed, `npm run lint` clean, `tsc --noEmit` clean. Trade-off: page scripts can read `sessionStorage`, so this is for local or internal use. Production needs a proxy or server session (noted in ARCHITECTURE).

**P6-T5 re-review over R1 to R3: FIX-FIRST.** P6-T5 stays unticked.

Confirmed in code: R1 `/metrics` has `require_api_key` (`api/app.py` L137). R2 `_sse_events` yields `error` and no `done` on `httpx.HTTPError`. R3 `authHeaders()` is used in `web/src/api.ts` and `web/src/hooks/useChatStream.ts`.

R4 (MEDIUM, new, from R2). `web/src/hooks/useChatStream.ts` handles only `token` and `citations` events. When the server sends `error`, the hook ignores it, returns the partial text as a successful answer, and the UI shows it with no error. Fix: handle `error` in the hook (set `error`, return null) with a red test first.

Out of code scope: finding 3 asked for a rate limit or ingress limit. This belongs to the project 04 ingress.

**R4 (web error event): done.** `web/src/hooks/useChatStream.ts` throws on an `error` event with its `detail`, so the catch sets `error` and returns null. The partial text is no longer saved as an answer. Red first: `useChatStream.test.ts` `reports the error event instead of returning a partial answer` failed (`expected { text: 'Partial ', ... } to be null`). Green: web `npm test` 11 passed, `npm run lint` clean, `tsc --noEmit` clean.

**P6-T5 re-review over R1 to R4: PASS.** Code findings 1 to 11 and R1 to R4 are fixed and confirmed in code. Pytest 140 passed, web `npm test` 11 passed, `ruff check .` and `ruff format --check` clean on the touched files. Finding 3's rate limit or ingress limit is out of code scope (project 04). Finding 12 (Docker checks) remains open under P6-T3 until a Docker machine is available.

## P6-T6: Azure runtime wiring

**Red first:** `tests/test_azure_wiring.py` was written before the code. Four tests failed: `test_rag_dependencies_use_azure_adapters` (503 configured LLM provider unavailable), `test_chat_answers_from_azure_with_citation` (3 respx routes not called), `test_search_runs_one_hybrid_query_without_scanning` (2 routes not called), `test_health_reports_remote_index_for_azure` (got `missing`). The two mismatched-provider tests already returned 503 and stay as guards.

**Green:** `src/copilot/providers.py` (new) has `build_embedder`, `build_llm` and `build_azure_search_store`. `config.py` adds `embedding_dimensions` (default 1536). `api/app.py`: `_build_search_components` pairs each store with its embedder (Azure store needs Azure embeddings; local store needs fake embeddings); RAG uses `build_llm`; the local index-file check applies only to the local store; the LLM 503 gate is removed; `/api/search` skips the empty-index scan for hybrid stores; `/api/health` returns `index: remote` for Azure.

**Result:** `python -m pytest -q` 146 passed (140 existing plus 6 new), exit 0. `ruff check .` clean. `ruff format --check` clean on the touched files. The one pytest warning is the FastAPI TestClient httpx deprecation from the environment, not from this change.

**How to verify:** From `07-ai-knowledge-copilot`, run `python -m pytest tests/test_azure_wiring.py -v`; expect 6 passed. All Azure calls are mocked with respx. A live check needs Azure keys and is part of the Phase 6 checkpoint.

**Status: DONE.** P6-T6 ticked in PROGRESS.

## P6-T7: Azure ingest

**Red first:** `tests/test_azure_ingest.py` was written before the code. The Azure test failed with `ValueError: Azure embeddings are not available in this task`. The two guard tests and the local test already passed.

**Green:** `src/copilot/ingest/__main__.py` `_ingest` now branches on `VECTOR_STORE`. For `azure` it requires `EMBEDDINGS_PROVIDER=azure`, builds the store and embedder with `build_azure_search_store` and `build_embedder` from `copilot.providers`, calls `ensure_index(settings.embedding_dimensions)` first, then runs `ingest_folder`. For `local` it requires `EMBEDDINGS_PROVIDER=fake` and keeps the JSON save. Mismatched pairs raise `ValueError`. The argparse description now says "configured vector store".

**Result:** `python -m pytest -q` 150 passed (146 plus 4 new cases), exit 0. `ruff check .` clean. `ruff format --check` clean on `ingest/__main__.py` and `tests/test_azure_ingest.py` (a missing trailing newline was fixed).

**How to verify:** From `07-ai-knowledge-copilot`, run `python -m pytest tests/test_azure_ingest.py -v`; expect 4 passed. All Azure calls are mocked with respx. A live run needs Azure keys and resources.

**Status: DONE.** P6-T7 ticked in PROGRESS.
