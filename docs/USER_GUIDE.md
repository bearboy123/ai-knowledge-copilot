# User Guide

## Run offline (no keys)
1. `cp .env.example .env` (defaults: fake providers, local index).
2. `python -m copilot.ingest corpus/` builds `data/index.json` from the sample runbooks.
3. `scripts/dev.ps1` (or `scripts/dev.sh`); open http://localhost:5173.
4. Ask "How do I fix a booking conflict error?" and click a citation to see the source chunk.

Fake mode answers are template-based: they show the retrieval and citation flow, not real language quality.

## Run with Azure
Wired in code and verified with mocked HTTP (`respx`); **not yet verified against live Azure resources**.
1. Create an Azure OpenAI resource with a chat deployment and a `text-embedding-3-small` deployment, and an Azure AI Search service (Free tier is enough).
2. In `.env` set `LLM_PROVIDER=azure`, `EMBEDDINGS_PROVIDER=azure`, `VECTOR_STORE=azure` and the endpoint, key, deployment, and `EMBEDDING_DIMENSIONS` (default `1536`) variables. `VECTOR_STORE=azure` requires `EMBEDDINGS_PROVIDER=azure` (mismatched pairs are rejected).
3. Run `python -m copilot.ingest corpus/`. It creates or updates the Azure AI Search index first (`ensure_index`), then embeds and uploads the chunks in batches.
4. Start the app as above. `GET /api/health` reports `"index": "remote"` when `VECTOR_STORE=azure`. Delete the Azure resources when finished.

## Run in a container
1. `docker compose up -d --build` (or `make up`). The image builds the web UI, then starts the API on port 8080 inside the container.
2. Open http://127.0.0.1:8081 (set `APP_PORT` in `.env` to change the host port). Port 8081 is bound to localhost only.
3. On first start, if `data/index.json` is missing, the container runs ingestion from `corpus/`.
4. Check with `curl http://127.0.0.1:8081/api/health`.

## Deploy on project 04
Project 04 (AKS) deploys this image; it does not build the app itself. Push `ai-knowledge-copilot:local` to the registry project 04 uses, then reference that tag in its deployment. Pass Azure settings through the cluster's secrets, not through `.env` files in the image. Project 04 is not built yet, so this is the intended path.

## API
- `POST /api/chat` `{ "question": "..." }` -> `{ "answer", "citations": [{ "id", "title", "path" }], "grounded": bool }`
- `POST /api/chat/stream` same body, Server-Sent Events: `token`, then `citations`, then `done`. If the upstream fails mid-stream, you get an `error` event instead of `done`.
- `POST /api/search` `{ "query": "...", "top_k": 4 }` -> sources without generation (used by project 05)
- `GET /api/sources/{id}` -> full chunk text
- `GET /api/health` -> `{ "status": "ok", "index": "ok" | "missing" }`

## Evals
`python evals/run.py` prints hit@k, citation accuracy and refusal accuracy. Results are kept in `docs/EVALS.md`.

## Troubleshooting
- Every answer is "I don't know": run ingestion, or lower `MIN_RELEVANCE`.
- 401 from Azure: check keys and deployment names.
- Search index errors after changing embedding model: delete the index and re-ingest (vector dimensions changed).
