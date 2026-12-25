# GitHub API Rate Limits

## Symptoms
A sync job fails with:

```
HttpError: 403 rate limit exceeded for user ID 1234567. Limit: 5000 requests per hour. Reset at 2026-03-14T10:12:00Z
```

A burst of write requests can instead return `You have exceeded a secondary rate limit. Please wait a few minutes before you try again.`

## Check the current budget
Call the rate-limit endpoint with the token the job uses:

```bash
curl -sS -H "Authorization: Bearer $GITHUB_TOKEN" https://api.github.com/rate_limit
```

Read `resources.core.remaining` and `resources.core.reset`. The reset value is a Unix timestamp.

## Reduce calls
- Use conditional requests. Send `If-None-Match` with the stored `ETag`. A `304 Not Modified` response does not count against the primary limit.
- Page with `per_page=100` instead of the default of 30.
- Use GraphQL when you need several fields from one object.

## Secondary limits
Secondary limits trigger on bursts, not totals. Space write requests at least one second apart, and honour the `Retry-After` header when it is present:

```python
time.sleep(int(response.headers.get("Retry-After", "60")))
```

## Retry policy
Retry only 403 and 429 responses, with exponential backoff starting at 2 seconds and capped at 5 minutes. Stop after five attempts and mark the job as failed so an operator sees it.
