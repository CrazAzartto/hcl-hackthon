# Answer evaluation (/api/ask)

Run at 2026-12-07T09:09:13+00:00 · embeddings **off** (BM25 only, DISABLE_EMBEDDINGS=true) · primary mode **extractive** · 63 questions from data/eval_questions.csv.

_llm run skipped: GROQ_API_KEY is not set; set it in the environment to evaluate LLM answers (not faked)._

| Metric | extractive |
|---|---|
| citation_correctness | 0.881 |
| citation_correctness_all | 0.81 |
| grounded_accuracy | 0.705 |
| abstention_precision | 0.882 |
| abstention_recall | 0.789 |
| conflict_detection_rate | 1.0 |
| llm_share | 0.0 |
| latency_p50_ms | 5 |
| latency_p95_ms | 6 |
| n_questions | 63 |
| n_answerable | 44 |
| n_answerable_answered | 42 |
| unexpected_conflicts | 1 |

### By question type — extractive

| type | n | answered | with conflict | abstained | llm | citation ok | grounded |
|---|---|---|---|---|---|---|---|
| direct | 25 | 23 | 1 | 1 | 0 | 22 | 21 |
| version | 8 | 8 | 0 | 0 | 0 | 8 | 6 |
| conflict | 3 | 0 | 3 | 0 | 0 | 3 | 3 |
| cross_doc | 3 | 3 | 0 | 0 | 0 | 3 | 1 |
| compare | 5 | 3 | 1 | 1 | 0 | 1 | 0 |
| unanswerable | 10 | 4 | 0 | 6 | 0 | - | - |
| ambiguous | 6 | 0 | 0 | 6 | 0 | - | - |
| restricted | 3 | 0 | 0 | 3 | 0 | - | - |

Definitions: citation_correctness = answered answerable rows with ≥1 valid citation of an expected doc+section (`_all` = every expected doc of a two-doc row); grounded_accuracy = answerable rows whose answer contains every key_fact (case-insensitive, commas and Rs./INR spacing normalised; abstaining counts as wrong); abstention precision/recall treat status `abstained` as the positive class vs `should_abstain`; conflict_detection_rate = `conflict` rows returned as `answered_with_conflict`; unexpected_conflicts = single-source rows (direct/version/unanswerable/ambiguous/restricted) wrongly returned as a conflict.

## Failure examples (one per failure kind, max 5)

- **Q45** (extractive, unanswerable, employee) — `should_have_abstained`; status answered/extractive; answer: "Exceptions are reviewed case by case; this policy does not define any category of exception that is approved a". Likely cause: the question shares words with a real clause, so it passes the evidence gate (§7.3 step 1); in extractive mode only the gate can abstain, so the closest clause is returned instead of a refusal (§7.3 step 4, known limit).
- **Q13** (extractive, direct, employee) — `citation_wrong (expected Data Protection and Privacy Policy | 4. Data Breaches)`; status answered/extractive; answer: "Personal data is at least Confidential. [S2] Requests from individuals to access or delete their personal data". Likely cause: retrieval ranked a passage that only shares surface words (or a document header) first; extractive mode cites whatever sentence of the top passages scores best.
- **Q06** (extractive, direct, employee) — `unexpected_conflict`; status answered_with_conflict/extractive; answer: "Meals during business travel are reimbursed up to INR 2,000 per day within India and USD 60 per day for intern". Likely cause: with embeddings off the detector falls back to word overlap >= 0.2, so two unrelated passages that both mention e.g. 'days' with different numbers are reported as a conflict.
- **Q38** (extractive, cross_doc, employee) — `citation_incomplete (expected both Procurement Policy | Code of Conduct)`; status answered/extractive; answer: "Employees involved in vendor selection must declare any relationship with a bidding vendor and step out of the". Likely cause: extractive mode returns 1-2 sentences, usually from one document, so the second document of a two-doc question is not cited.
- **Q02** (extractive, direct, employee) — `abstained_on_answerable (weak_evidence)`; status abstained/abstained; answer: "The supplied documents do not clearly answer this question.". Likely cause: evidence gate too strict for this phrasing (weak_evidence = top passage covers < 30 % of the question's content words) or the right passage was not ranked first.

All 26 failed checks: `eval/results/answers_errors.csv`.
