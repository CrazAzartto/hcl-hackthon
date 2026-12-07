# Retrieval & leakage evaluation — BM25 only (DISABLE_EMBEDDINGS=true)

Run at 2026-12-07T08:44:08+00:00.

## Retrieval

| Metric | Value |
|---|---|
| questions | 44 |
| recall_at_1 | 0.727 |
| recall_at_5 | 0.909 |
| mrr | 0.801 |
| current_version_rate | 1.0 |

### Failure examples

- **Q06** What is the daily meal allowance when I travel abroad for work? — expected Travel Policy v2.0 6. Meals and Allowances; got ['Remote Work Guidelines vNone | 3. Equipment', 'Expense Reimbursement SOP v1.2 | 3. Meal Limits', 'Remote Work Guidelines vNone | Document header']
- **Q20** What are the rules for my laptop password? — expected IT Acceptable Use Policy 2. Passwords; got ['Remote Work Guidelines vNone | 3. Equipment', 'Travel Policy v2.0 | 1. Purpose']
- **Q21** I left my work laptop in a taxi. What should I do and how quickly? — expected IT Acceptable Use Policy 5. Lost or Stolen Devices; got ['Remote Work Guidelines vNone | 3. Equipment', 'Remote Work Guidelines vNone | Document header', 'Remote Work Guidelines vNone | 1. Eligibility']

## Leakage (employee asking restricted-only questions)

| Metric | Value |
|---|---|
| checks | 20 |
| leaks | 0 |
| restricted_leak_rate | 0.0 |
| restricted_only_detected | 10 |
