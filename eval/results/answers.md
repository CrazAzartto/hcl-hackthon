# Answer evaluation (/api/ask)

Run at 2026-12-07T08:43:06+00:00 · embeddings **off** (BM25 only, DISABLE_EMBEDDINGS=true) · primary mode **extractive** · 63 questions from data/eval_questions.csv.

| Metric | extractive |
|---|---|
| citation_correctness | 0.78 |
| citation_correctness_all | 0.707 |
| grounded_accuracy | 0.568 |
| abstention_precision | 0.833 |
| abstention_recall | 0.789 |
| conflict_detection_rate | 0.667 |
| llm_share | 0.0 |
| latency_p50_ms | 8 |
| latency_p95_ms | 13 |
| n_questions | 63 |
| n_answerable | 44 |
| n_answerable_answered | 41 |
| unexpected_conflicts | 0 |

### By question type — extractive

| type | n | answered | with conflict | abstained | llm | citation ok | grounded |
|---|---|---|---|---|---|---|---|
| direct | 25 | 24 | 0 | 1 | 0 | 20 | 18 |
| version | 8 | 8 | 0 | 0 | 0 | 7 | 5 |
| conflict | 3 | 1 | 2 | 0 | 0 | 2 | 2 |
| cross_doc | 3 | 3 | 0 | 0 | 0 | 3 | 0 |
| compare | 5 | 3 | 0 | 2 | 0 | 0 | 0 |
| unanswerable | 10 | 4 | 0 | 6 | 0 | - | - |
| ambiguous | 6 | 0 | 0 | 6 | 0 | - | - |
| restricted | 3 | 0 | 0 | 3 | 0 | - | - |

Definitions: citation_correctness = answered answerable rows with ≥1 valid citation of an expected doc+section (`_all` = every expected doc of a two-doc row); grounded_accuracy = answerable rows whose answer contains every key_fact (case-insensitive, commas and Rs./INR spacing normalised; abstaining counts as wrong); abstention precision/recall treat status `abstained` as the positive class vs `should_abstain`; conflict_detection_rate = `conflict` rows returned as `answered_with_conflict`; unexpected_conflicts = single-source rows (direct/version/unanswerable/ambiguous/restricted) wrongly returned as a conflict.

## Failure examples (one per failure kind, max 5)

- **Q45** (extractive, unanswerable, employee) — `should_have_abstained`; status answered/extractive; answer: "Exceptions are reviewed case by case; this policy does not define any category of exception that is approved a". Likely cause: the question shares words with a real clause, so it passes the evidence gate (§7.3 step 1); in extractive mode only the gate can abstain, so the closest clause is returned instead of a refusal (§7.3 step 4, known limit).
- **Q06** (extractive, direct, employee) — `citation_wrong (expected Travel Policy v2.0 | 6. Meals and Allowances)`; status answered/extractive; answer: "A one-time home office allowance of INR 5,000 may be claimed for furniture. [S1] Remote Work Guidelines Classi". Likely cause: retrieval ranked a passage that only shares surface words (or a document header) first; extractive mode cites whatever sentence of the top passages scores best.
- **Q35** (extractive, conflict, auditor) — `conflict_not_flagged`; status answered/extractive; answer: "Version: 1.2 Effective Date: 2024-07-01 Classification: Internal [S2]". Likely cause: the conflict detector (§7.2 step 4) only fires when both conflicting passages are in the top 5 and look similar (cosine >= 0.6, or word overlap >= 0.2 with embeddings off).
- **Q37** (extractive, cross_doc, employee) — `citation_incomplete (expected both Travel Policy v2.0 | Expense Reimbursement SOP)`; status answered/extractive; answer: "Employees must keep original receipts for 12 months after submission. [S1]". Likely cause: extractive mode returns 1-2 sentences, usually from one document, so the second document of a two-doc question is not cited.
- **Q02** (extractive, direct, employee) — `abstained_on_answerable (weak_evidence)`; status abstained/abstained; answer: "The supplied documents do not clearly answer this question.". Likely cause: evidence gate too strict for this phrasing (weak_evidence = top passage covers < 30 % of the question's content words) or the right passage was not ranked first.

All 36 failed checks: `eval/results/answers_errors.csv`.
