# Evaluation harness

The eval harness checks retrieval and grounding quality against a fixed golden set in
`evals/golden.json`. It builds an in-memory index from `corpus/` and runs both retrieval
and the full answer pipeline.

## Run it

From `07-ai-knowledge-copilot`:

```powershell
python evals/run.py
```

The default `--provider fake` runs offline with the fake embedder, fake LLM, and an
in-memory index. It writes nothing to `data/`. The exit code is 0 when the gates pass and 1
when they fail. `--provider azure` is reserved for the Azure adapters (P6-T1) and exits with
a clear message until they exist.

## Golden set

`evals/golden.json` has 20 items:

- 16 answerable items: two questions per runbook in `corpus/`. Each lists `expected_paths`.
- 4 off-topic items: `expect_refusal: true`.

## Metrics

| Metric | Definition | Gate |
|---|---|---|
| hit@4 | An expected path is among the top 4 retrieved chunks (answerable items) | >= 0.75 |
| citation accuracy | The answer cites at least one expected path (answerable items) | reported |
| refusal accuracy | The answer is a refusal (off-topic items) | == 1.00 |

## Latest results (fake providers)

| Question | Type | hit@4 | cited | refused |
|---|---|---|---|---|
| Why does creating a booking return 409 Conflict for resource R-102? | answerable | yes | yes | - |
| How do I clear a stale hold left by a crashed client? | answerable | yes | yes | - |
| How do I check the GitHub API rate limit budget for my token? | answerable | yes | yes | - |
| What retry policy applies to 403 and 429 responses from GitHub? | answerable | yes | yes | - |
| Why does the pipeline graph show a job with no incoming edge? | answerable | yes | yes | - |
| How do I clear the pipeline graph cache after fixing the needs list? | answerable | yes | yes | - |
| How do I load a locally built Docker image into a kind cluster? | answerable | yes | yes | - |
| What does ErrImageNeverPull mean when deploying to kind? | answerable | yes | yes | - |
| How do I ignore a field that a webhook changes in an Argo CD application? | answerable | yes | yes | - |
| What is the difference between OutOfSync and Degraded in Argo CD? | answerable | yes | yes | - |
| What does too many clients already mean for PostgreSQL? | answerable | yes | yes | - |
| What should I check when PostgreSQL reports password authentication failed for user app? | answerable | yes | yes | - |
| How do I store a rotated GitHub token in the CI secret store? | answerable | yes | yes | - |
| When should I revoke the old GitHub token after rotating it? | answerable | yes | yes | - |
| How often should the incident channel be updated for a SEV1 incident? | answerable | yes | yes | - |
| How quickly must on-call be paged for a SEV2 incident? | answerable | yes | yes | - |
| What is the capital of France? | off-topic | - | - | yes |
| How do I bake sourdough bread at home? | off-topic | - | - | yes |
| Who won the football World Cup in 2018? | off-topic | - | - | yes |
| Write a short poem about the ocean. | off-topic | - | - | yes |

- hit@4: 1.00 (gate >= 0.75)
- citation accuracy: 1.00
- refusal accuracy: 1.00 (gate == 1.0)

## Known limits

- The fake embedder is a hashed bag of words, so these numbers measure lexical overlap, not
  semantic quality. Real embeddings (Azure, P6-T1) need their own run before the numbers
  mean anything for production.
- Two fake-embedder changes were needed for the refusal gate to pass. First, function words
  (for example "the", "is", "of") are no longer counted in the vectors, because they inflated
  scores for unrelated questions. BM25 still sees every token. Second, the default dimension
  rose from 256 to 4096, because hash collisions at 256 let unrelated questions clear the
  0.2 relevance floor. Any index saved with 256 dimensions must be rebuilt.
