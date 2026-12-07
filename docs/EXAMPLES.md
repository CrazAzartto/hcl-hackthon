# PolicyLens — Worked Examples (real API responses)

Every JSON block below is a **real response from the hosted API** (`https://policylens-api.vercel.app/api`),
captured on 2026-12-07 (about 08:43 UTC). We trimmed long fields (`passages`, `disclaimer`, `latency_ms`) and
nothing else: values are copied as returned. Web app: https://policylens-web-neon.vercel.app.

> **Mode used for every example: extractive, keyword (BM25) retrieval only.**
> `GET /api/health` → `{"status":"ok","db":"ok","llm":"disabled","embedding_model":"fallback","documents":12,"chunks":77}`
>
> The hosted deployment has **no LLM key** and **no embedding model** (too large for Vercel, see [DEPLOYMENT.md](DEPLOYMENT.md)).
> So answers are the **closest matching sentences, copied word for word** from the top passages (`answer_mode: "extractive"`),
> and the UI labels them "Closest matching text — not verified by the language model".
> **With the LLM on** (`GROQ_API_KEY` set; local runs also add MiniLM vectors + RRF fusion):
> the answer is a short paraphrase with `[S#]` markers, `answer_mode: "llm"`, and each sentence passes the citation
> validator; the LLM can also refuse with `INSUFFICIENT_EVIDENCE` (see Example 3). Access control, version
> handling, conflict detection, the evidence gate and the audit log work **the same in both modes**.

> **Update, 2026-12-07 ~09:00 UTC — LLM now on.** A Groq key was added to the hosted API
> (`GROQ_MODEL=openai/gpt-oss-120b`, fallback `openai/gpt-oss-20b`; the Llama 3.x models were shut down by Groq on 2026-08-16).
> The **JSON blocks below were captured before that, in extractive mode**; the **screenshots were taken after, with the LLM on**,
> so their answer text is a short validated paraphrase (`answer_mode: "llm"`) instead of copied sentences. Live spot check after
> the switch: claims deadline, meal-limit conflict, annual leave and the auditor's CISO question were answered by the LLM with
> valid citations; the pets question (answered with unrelated text in extractive mode) is now refused (`no_supporting_passage`);
> provident fund (`weak_evidence`) and the employee CISO question (`restricted_only`) are refused exactly as before. Some answers
> still fall back to extractive when the citation validator cannot verify any LLM sentence — by design.

Demo users: `emp1` (employee), `aud1` (auditor), `admin`. Requirement IDs (FR-xx) refer to [ARCHITECTURE.md](ARCHITECTURE.md).

---

## Example 1 — Directly answerable question

**Asked by:** `emp1` (employee) · `POST /api/ask` `{"question": "When must travel expense claims be submitted?"}`

```json
{
  "query_id": 39, "status": "answered", "answer_mode": "extractive",
  "answer": "Claims must be submitted within 15 days of trip completion. [S1] Each claim must be filed in the expense portal using Form TR-2 and include itemised receipts for every expense above INR 500. [S1]",
  "citations": [
    { "marker": "S1", "chunk_id": 51, "doc_id": 8, "doc_title": "Travel Policy", "version": "2.0",
      "effective_date": "2025-04-01", "section": "4. Claims Submission", "page": 2,
      "quote": "Claims must be submitted within 15 days of trip completion.", "valid": true }
  ],
  "confidence": 0.65,
  "version_notes": [
    { "kind": "newer_version_exists",
      "message": "Travel Policy v1.0 (superseded) also matches; Travel Policy v2.0 (effective 2025-04-01) is used.",
      "doc_ids": [1, 8], "chunk_ids": [5, 51] }
  ],
  "conflicts": [], "abstain_reason": null, "missing_evidence": null
}
```

![Example 1 — answered with citation and version note](screenshots/example1_answered.jpg)

**What this shows**
- **FR-03 grounded answer:** "15 days" is quoted verbatim from Travel Policy v2.0 §4, page 2; `valid: true` means the quote was checked against the stored chunk.
- **FR-04 version awareness:** superseded v1.0 §4 (chunk 5, which says *30 days*) actually ranked first in BM25; the version resolver dropped it, answered from v2.0 and added the `newer_version_exists` note instead of silently mixing versions.
- **FR-08 audit:** `query_id: 39` is the handle used to replay this answer in Example 5.

---

## Example 2 — Cross-document comparison

### 2a. Two current documents disagree

**Asked by:** `emp1` · `POST /api/ask` `{"question": "What is the daily meal limit on business travel?"}`

```json
{
  "query_id": 40, "status": "answered_with_conflict", "answer_mode": "extractive",
  "answer": "Meal expenses are reimbursed up to INR 1,500 per day per employee. [S1] Client entertainment meals require the client name and the business purpose on the claim. [S1] Conflicting source: Meals during business travel are reimbursed up to INR 2,000 per day within India and USD 60 per day for international travel. [S4]",
  "citations": [
    { "marker": "S1", "chunk_id": 11, "doc_title": "Expense Reimbursement SOP", "version": "1.2",
      "effective_date": "2024-07-01", "section": "3. Meal Limits", "page": null,
      "quote": "Meal expenses are reimbursed up to INR 1,500 per day per employee.", "valid": true },
    { "marker": "S4", "chunk_id": 53, "doc_title": "Travel Policy", "version": "2.0",
      "effective_date": "2025-04-01", "section": "6. Meals and Allowances", "page": 3,
      "quote": "Meals during business travel are reimbursed up to INR 2,000 per day within India and USD 60 per day for international travel.", "valid": true }
  ],
  "confidence": 0.45,
  "conflicts": [
    { "message": "Expense Reimbursement SOP v1.2 §3. Meal Limits and Travel Policy v2.0 §6. Meals and Allowances state different values for the same rule (INR 1,500 vs INR 2,000) — both are cited; check with the policy owner.",
      "chunk_ids": [11, 53] }
  ],
  "version_notes": [
    { "kind": "newer_version_exists", "message": "Travel Policy v1.0 (superseded) also matches; Travel Policy v2.0 (effective 2025-04-01) is used.", "doc_ids": [1, 8] },
    { "kind": "conflict", "message": "(same text as conflicts[0])", "doc_ids": [2, 8], "chunk_ids": [11, 53] }
  ]
}
```

![Example 2a — conflict between Expense SOP and Travel Policy](screenshots/example2_conflict.jpg)

### 2b. Version comparison — Travel Policy v1.0 vs v2.0

**Asked by:** `aud1` (auditor) · `GET /api/families` gives the ids (Travel Policy: v1.0 = 1 superseded, v2.0 = 8 approved) → `POST /api/compare` `{"doc_a_id": 1, "doc_b_id": 8}`

```json
{
  "query_id": 41,
  "doc_a": { "id": 1, "title": "Travel Policy", "version": "1.0" },
  "doc_b": { "id": 8, "title": "Travel Policy", "version": "2.0" },
  "rows": [
    { "section_a": "Document header", "section_b": "Document header", "change": "modified", "similarity": 0.78 },
    { "section_a": "1. Purpose", "section_b": "1. Purpose", "change": "modified", "similarity": 0.66 },
    { "section_a": "2. Scope", "section_b": "2. Scope", "change": "same", "similarity": 1.0 },
    { "section_a": "3. Booking", "section_b": "3. Booking", "change": "modified", "similarity": 0.63 },
    { "section_a": "4. Claims", "section_b": "4. Claims Submission", "change": "modified", "similarity": 0.54,
      "chunk_a": 5, "chunk_b": 51,
      "text_a": "Travel expense claims must be submitted within 30 days of trip completion. Claims must include original receipts for every expense above INR 500. Late claims require approval from the Finance Controller.",
      "text_b": "Claims must be submitted within 15 days of trip completion. Each claim must be filed in the expense portal using Form TR-2 and include itemised receipts for every expense above INR 500. Claims submitted after 15 days are rejected unless the Finance Controller grants a written extension.",
      "diff": [
        { "op": "delete", "text": "Travel expense claims" }, { "op": "insert", "text": "Claims" },
        { "op": "equal", "text": " must be submitted within " },
        { "op": "delete", "text": "30" }, { "op": "insert", "text": "15" },
        { "op": "equal", "text": " days of trip completion. " },
        "… 25 more ops (original → itemised, Form TR-2 added, late-claim rule rewritten) …"
      ] },
    { "section_a": "5. Exceptions", "section_b": "5. Exceptions", "change": "modified", "similarity": 0.14 },
    { "section_a": "6. Meals and Allowances", "section_b": "6. Meals and Allowances", "change": "modified", "similarity": 0.56 },
    { "section_a": null, "section_b": "7. Travel Advances", "change": "added", "similarity": 0.0 }
  ],
  "summary": "Document header modified: '1.0' → '2.0', '2023-01-01' → '2025-04-01'; §1 Purpose modified: … §4 Claims → §4 Claims Submission modified: '30' → '15', 'approval' → '15', 'Travel expense claims' → 'Claims'; §5 Exceptions modified: … §6 Meals and Allowances modified: '1,800' → '2,000', … and 1 more changed section.",
  "summary_mode": "rule"
}
```

**2c. With a topic** — `{"doc_a_id": 1, "doc_b_id": 8, "topic": "claim submission deadline"}` (`query_id: 42`) keeps only the
matching rows: `4. Claims → 4. Claims Submission` (modified) and `7. Travel Advances` (added — its text says advances are
settled "within 15 days of trip completion"). Summary: *"§4 Claims → §4 Claims Submission modified: '30' → '15', 'approval' → '15', 'Travel expense claims' → 'Claims'; §7 Travel Advances added."*

![Example 2b — side-by-side compare of Travel Policy v1.0 and v2.0](screenshots/example2_compare.jpg)

**What this shows**
- **FR-04 conflict detection:** two *current* documents give different numbers for the same rule (INR 1,500 vs INR 2,000). Status is `answered_with_conflict`; both sources are cited and nothing is merged or averaged. Confidence drops to 0.45.
- **FR-05 comparison:** sections are aligned by number (even when renamed: "Claims" → "Claims Submission"), each row gets `same / modified / added / removed`, and a word-level diff pinpoints `30 → 15`.
- **FR-04:** compare is the one place that deliberately reads a superseded version.
- **Extractive vs LLM:** without the LLM the summary is generated by rules from the diff, so it lists raw word swaps (including noise like `'approval' → '15'`). With the LLM on, the summary is one or two sentences citing `[A#]/[B#]` rows, e.g. "The submission deadline was shortened from 30 to 15 days".

---

## Example 3 — Unanswerable and unclear questions

### 3a. Not covered by any document → refused

**Asked by:** `emp1` · `POST /api/ask` `{"question": "Does the company match my provident fund contributions?"}`

```json
{
  "query_id": 44, "status": "abstained", "answer_mode": "abstained",
  "answer": "The supplied documents do not clearly answer this question.",
  "abstain_reason": "weak_evidence",
  "missing_evidence": "The closest passage (IT Acceptable Use Policy v2.0 §4. Personal Use) does not mention: match, provident, fund, contribution.",
  "citations": [
    { "marker": "S1", "chunk_id": 39, "doc_title": "IT Acceptable Use Policy", "version": "2.0", "section": "4. Personal Use",
      "page": null, "quote": "Limited personal use of company devices is allowed if it does not interfere with work.", "valid": true }
  ],
  "confidence": 0.0, "conflicts": []
}
```

![Example 3 — abstained with the missing evidence](screenshots/example3_abstained.jpg)

The evidence gate refused **before** any answer was written: the best passage covers too few of the question's
content words, and `missing_evidence` names exactly which ones are missing. The citation shows the closest passage
so the user can see *why* it is not an answer.

### 3b. "Are policy exceptions automatically approved?" — what extractive mode does

**Asked by:** `emp1` · `query_id: 45`

```json
{
  "status": "answered", "answer_mode": "extractive",
  "answer": "Exceptions are reviewed case by case; this policy does not define any category of exception that is approved automatically. [S1]",
  "citations": [ { "marker": "S1", "chunk_id": 52, "doc_title": "Travel Policy", "version": "2.0", "section": "5. Exceptions",
                   "page": 3, "quote": "Exceptions are reviewed case by case; this policy does not define any category of exception that is approved automatically.", "valid": true } ],
  "confidence": 0.65, "abstain_reason": null
}
```

Honest reading: our evaluation set labels this question *unanswerable* (no document establishes automatic
approval). Extractive mode cannot refuse by meaning — it only refuses when the evidence gate fires — so it shows the
**closest clause**, Travel Policy v2.0 §5. Here that clause happens to state the limit of the policy itself
("does not define any category … approved automatically"), so the output is faithful, but it is shown as an
answer, not a refusal. **With the LLM on**, the prompt rule *"if the passages do not answer, reply exactly
`INSUFFICIENT_EVIDENCE: <what is missing>`"* turns this into `status: "abstained"`, `abstain_reason:
"no_supporting_passage"`, with the LLM's sentence as `missing_evidence` (backend `services/qa.py`; unit-tested in
`test_qa.py::test_insufficient_evidence_abstains`). This is a documented limit (ARCHITECTURE §7.3 step 4).

### 3c. Too vague → clarifying question

**Asked by:** `emp1` · `{"question": "What's the limit?"}` · `query_id: 46`

```json
{
  "status": "abstained", "answer_mode": "abstained",
  "answer": "Your question is too short to answer reliably from the policy documents.",
  "abstain_reason": "ambiguous_question",
  "missing_evidence": "The question does not say which policy, situation or rule it is about.",
  "clarifying_question": "Which topic do you mean: Travel Policy v1.0 §5. Exceptions? Please add more detail (policy, situation or amount).",
  "citations": [], "confidence": 0.0
}
```

**What this shows**
- **FR-06 abstention:** the system says "I don't know" with a machine-readable reason (`weak_evidence`, `ambiguous_question`) and tells the user what is missing or what to add.
- **Known limits (extractive mode):** the clarifying question offers only one candidate topic, and here it is a superseded section. A generic question such as *"What is the company's policy on bringing pets to the office?"* (`query_id: 43`) was **not** refused: it returned two unrelated "Purpose" sentences with `confidence: 0.32`, which the UI flags as "Low confidence (32%) — verify with policy owner". The LLM's `INSUFFICIENT_EVIDENCE` rule is the fix for both.

---

## Example 4 (bonus) — Access control

Same question, two roles: *"How quickly must a critical security incident be escalated to the CISO?"*
The answer lives only in the **restricted** Information Security Incident Response SOP.

**As `emp1` (employee)** — `query_id: 47`
```json
{ "status": "abstained", "answer_mode": "abstained",
  "answer": "I can't answer from documents available to you.",
  "abstain_reason": "restricted_only", "citations": [], "confidence": 0.0 }
```

**As `aud1` (auditor)** — `query_id: 48`
```json
{ "status": "answered", "answer_mode": "extractive",
  "answer": "Sev-1 incidents must be escalated to the Chief Information Security Officer within 30 minutes and to the executive crisis bridge within 1 hour. [S1] Sev-2 incidents are escalated to the Security Operations lead within 4 hours. [S1]",
  "citations": [ { "marker": "S1", "chunk_id": 58, "doc_title": "Information Security Incident Response SOP", "version": "1.0",
                   "effective_date": "2025-05-01", "section": "3. Escalation", "page": 2,
                   "quote": "Sev-1 incidents must be escalated to the Chief Information Security Officer within 30 minutes and to the executive crisis bridge within 1 hour.", "valid": true } ],
  "confidence": 0.6, "version_notes": [], "conflicts": [] }
```

**`GET /api/queries` as `emp1`** → `403`
```json
{ "error": { "code": "FORBIDDEN", "message": "requires role: auditor, admin", "details": [] } }
```

![Access control — employee sees a restricted-only refusal](screenshots/access_restricted.jpg)

**What this shows**
- **FR-07 role-based access (§8 security):** restricted chunks are filtered **before** retrieval. The employee's response contains no restricted title, section or text — only the fact that a restricted match existed (`restricted_only`). The auditor gets the cited answer.
- The audit log is role-protected on the server (403), not just hidden in the UI.

---

## Example 5 (bonus) — Audit and reproducibility

**Asked by:** `aud1` · `GET /api/queries/39` (the Example 1 question asked by `emp1`)

```json
{
  "query_id": 39, "kind": "ask", "question": "When must travel expense claims be submitted?",
  "user": "emp1", "created_at": "2026-12-07T08:43:09.061141Z",
  "status": "answered", "answer_mode": "extractive", "model": null, "confidence": 0.65, "latency_ms": 867,
  "citations": [ "… same as Example 1 …" ],
  "passages": [
    { "chunk_id": 51, "rank": 1, "doc_id": 8, "doc_title": "Travel Policy", "version": "2.0", "section": "4. Claims Submission", "page_start": 2, "score_rrf": 0.01613, "used_in_answer": true,
      "text": "Claims must be submitted within 15 days of trip completion. Each claim must be filed in the expense portal using Form TR-2 …" },
    { "chunk_id": 13, "rank": 2, "doc_title": "Expense Reimbursement SOP", "version": "1.2", "section": "5. Payment", "score_rrf": 0.01587, "used_in_answer": false },
    { "chunk_id": 12, "rank": 3, "doc_title": "Expense Reimbursement SOP", "version": "1.2", "section": "4. Submission Process", "score_rrf": 0.01562, "used_in_answer": false },
    "… ranks 4–8 (chunks 9, 14, 8, 10, 52) …"
  ],
  "feedback": []
}
```

**What this shows**
- **FR-08 audit trail:** every `/ask` and `/compare` stores who asked, when, the answer mode, model (`null` = no LLM), latency and the exact ranked passages (chunk id + document version + whether each was used).
- **Reproducibility:** a reviewer can open chunk 51 of Travel Policy v2.0 and confirm the answer word for word. Feedback (thumbs up/down with an issue type) attaches to the same `query_id`.

---

## Example 6 (bonus) — Offline / no-API-key mode

All examples above ran with **`llm: "disabled"`** and **no embedding model**. Nothing failed: retrieval used BM25,
answers used the extractive fallback, comparison used the rule summary, and access control, version notes,
conflicts, abstention and the audit log all worked. The same fallback is used automatically when the LLM is
configured but times out (`LLM_TIMEOUT_S=8`), returns 429, or produces sentences that fail citation validation —
so the app always returns a grounded, cited result or an explicit refusal.
