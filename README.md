# AI Knowledge Copilot

A retrieval-augmented generation (RAG) chat app that answers questions about engineering docs and runbooks with **cited sources**. It ingests Markdown, chunks it, embeds it, runs hybrid search (vector + keyword), and asks an LLM to answer only from the retrieved sources, or say "I don't know". Quality is measured with an evaluation set, and every request is traced with token and cost data.

Runs fully offline for development and CI (fake embeddings, fake LLM, local index). Switch to **Azure OpenAI** and **Azure AI Search** with environment variables. Deployed on the platform from project 04, and used by the agent in project 05 as its runbook search tool.

## Stack (pinned)
Python 3.12, FastAPI, pydantic 2 + pydantic-settings, httpx, pytest, respx, ruff, OpenTelemetry. UI: React 18 + Vite 5 + TypeScript (`web/`). Cloud: Azure OpenAI (chat + `text-embedding-3-small`), Azure AI Search (REST API `2024-07-01`), optional Azure AI Content Safety.

## Quick start
```
cp .env.example .env                      # defaults run offline, no keys needed
scripts/build.ps1 ; scripts/test.ps1
python -m copilot.ingest corpus/          # build the local index (after P2-T5)
scripts/dev.ps1                           # UI http://localhost:5173, API http://localhost:8081
```

## Demo

Offline (no keys). The fake LLM writes template answers, so this shows the retrieval and citation flow, not answer quality.

1. Run `cp .env.example .env` (defaults: fake providers, local index).
2. Run `python -m copilot.ingest corpus/` to build `data/index.json` from the sample runbooks.
3. Run `scripts/dev.ps1` and open http://localhost:5173.
4. Ask "How do I fix a booking conflict error?". The answer streams in with `[n]` citations. Click a citation chip to see the source chunk.
5. Ask "What is the capital of France?". Expect "I don't know." with the "No grounded answer" label and no citation chips.

Screenshot: `docs/images/chat.png` (placeholder, not captured yet).

Azure: wired in code (P6-T6/P6-T7) and verified with mocked HTTP (`respx`); **not yet verified against live Azure resources**. Both `VECTOR_STORE=azure` and `EMBEDDINGS_PROVIDER=azure` must be set together (mismatched pairs are rejected). Setup notes are in [User guide](docs/USER_GUIDE.md#run-with-azure).

### Eval results (fake providers)

| Metric | Result | Gate |
|---|---|---|
| hit@4 | 1.00 | >= 0.75 |
| citation accuracy | 1.00 | reported |
| refusal accuracy | 1.00 | == 1.00 |

These numbers measure lexical overlap on 20 golden questions, not answer quality. Real Azure embeddings have not been evaluated. Per-question results are in [Evals](docs/EVALS.md).

## Docs
[Architecture](docs/ARCHITECTURE.md) | [User guide](docs/USER_GUIDE.md) | [Working with the repo](docs/CONTRIBUTING.md) | [Plan](IMPLEMENTATION_PLAN.md) | [Progress](PROGRESS.md) | [Prompts](prompts/)
