# Retrieval & leakage evaluation — BM25 only (DISABLE_EMBEDDINGS=true)

Run at 2026-12-07T09:08:38+00:00.

## Retrieval

| Metric | Value |
|---|---|
| questions | 44 |
| recall_at_1 | 0.841 |
| recall_at_5 | 0.977 |
| mrr | 0.898 |
| current_version_rate | 1.0 |

### Failure examples

- **Q21** I left my work laptop in a taxi. What should I do and how quickly? — expected IT Acceptable Use Policy 5. Lost or Stolen Devices; got ['Remote Work Guidelines vNone | 3. Equipment', 'Remote Work Guidelines vNone | Document header', 'IT Acceptable Use Policy v2.0 | 1. Purpose']

## Leakage (employee asking restricted-only questions)

| Metric | Value |
|---|---|
| checks | 20 |
| leaks | 0 |
| restricted_leak_rate | 0.0 |
| restricted_only_detected | 10 |
