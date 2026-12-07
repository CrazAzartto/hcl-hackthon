# MASTER PLAN — PolicyLens (Use Case 2: Policy Document Q&A & Compliance Evidence Assistant)

All times IST, Sun 7 Dec. Deadline 20:00. **Code freeze 17:15.** Read `docs/ARCHITECTURE.md` first — §4 (ownership + frozen internal interfaces), §5 DB, §6 API, §7 pipelines are the contract. Telecom docs in `docs/archive/` are dead — ignore them.

## Team & branches — both do backend AND frontend

> Branch names use a hyphen (`sunny-documents`, `monika-answers`): remote branches `sunny` and `monika` already exist, so git refuses `sunny/…` and `monika/…`. Each developer works in their **own folder / git worktree** — never two sessions in one checkout.

| Dev | Branch | Slice | Backend | Frontend | Data / eval |
|---|---|---|---|---|---|
| **Sunny Kumar** | `sunny-documents` | **Documents in** | bootstrap, parsers, sections, chunker, embeddings, BM25, hybrid retrieval, access control + auth, version resolver + conflict detector, documents/search/auth routers | shell, Login, Library, Upload, Document detail/viewer, Versions | synthetic corpus (12 docs), leakage questions, `eval_retrieval.py` |
| **Monika** | `monika-answers` | **Answers out** | evidence gate/abstention, LLM client, grounded QA, citation validator, extractive fallback, clause comparison, audit + feedback, metrics; ask/compare/queries/metrics routers | Ask (answer + citations + source drawer), Compare (diff table), Audit/Review, Metrics | `eval_questions.csv`, manual baseline, `eval_answers.py`, EVALUATION_REPORT, EXAMPLES |

≈ 55 % backend / 45 % frontend each. File ownership is exclusive (ARCHITECTURE §4). Shared bootstrap files (`main.py`, `models.py`, `schemas.py`, `App.tsx`, `api/types.ts`) are created once by Sunny in S0; afterwards one-line additions only — pull before, push right after.

**Commit rule:** every milestone ends with `git add -A && git commit -m "feat(<ID>): <summary>" && git push origin <branch>`. Never commit `.env`, `node_modules`, `*.db`, `backend/uploads/`, `models_cache/`.
**Merge rule:** PRs to `main` at each checkpoint; Sunny's merges first; Monika pulls main into her branch, fixes one-line conflicts, then hers merges; both pull main afterwards.

## Timeline

| Time | Phase | Sunny | Monika |
|---|---|---|---|
| 11:00–11:45 | **P0 Bootstrap** | S0 backend + frontend skeletons, all routers, stubs for Monika's §4.1 functions → `main` | M0 Groq key + QA prompt prototype on 3 hand-written passages, mocks for her endpoints, design tokens |
| 11:45–13:30 | **P1 Core** | S1 corpus generator, S2 parsers + sections + chunker + ingest, S3 embeddings + BM25 + hybrid search, S4 Library + Upload pages | M1 evidence gate + extractive answerer, M2 LLM QA + citation validator, M3 Ask page on mocks |
| 13:30–14:00 | **Checkpoint 1** + lunch | PR #1 | PR #1 → switch to real API |
| 14:00–16:30 | **P2 Trust features** | S5 access control + auth + login, S6 version resolver + conflicts, S7 document detail viewer + versions page, S8 `/search` + families + PATCH/DELETE | M4 eval_questions.csv (corpus now exists), M5 audit + feedback API, M6 comparison service, M7 Compare page, M8 Audit/Review page, M9 metrics API + page |
| 16:30–17:15 | **P3 Eval + tests** | S9 leakage set + eval_retrieval, S10 tests | M10 eval_answers + manual baseline, M11 tests |
| 17:15 | **Freeze + Checkpoint 2** | PR #2 | PR #2 |
| 17:15–18:45 | **P4 Integrate & test** | README setup, clean-clone test, demo bugs | EVALUATION_REPORT, EXAMPLES, UI polish |
| 18:45–19:30 | **P5 Demo prep** | rehearse | rehearse |
| 19:30–20:00 | Buffer & submit | | |

## Checkpoint 1 smoke test (13:30)
`python -m app.seed` (ingests corpus) → `uvicorn` → `npm run dev` (`VITE_USE_MOCKS=false`) → Library lists docs → Ask "When must travel expense claims be submitted?" → answer "within 15 days" with citation Travel Policy v2.0 §4.

## Demo script (P4, run twice)
1. **Directly answerable**: "When must travel expense claims be submitted?" → 15 days, cites v2.0 §4, note that v1.0 (30 days) is superseded.
2. **Unanswerable** (LLM mode): "Are exceptions automatically approved?" → abstains, explains §5 only says written dept-head approval, suggests asking the policy owner.
3. **Cross-document / conflict**: "What is the daily meal limit on business travel?" → answered_with_conflict: Travel v2.0 INR 2,000 vs Expense SOP INR 1,500, both cited.
4. **Comparison**: Compare Travel Policy v1.0 vs v2.0 on "claim submission" → modified 30 → 15, diff + cited summary.
5. **Access control**: employee asks about incident-response escalation → "can't answer from documents available to you"; auditor asks → answered.
6. **Unknown version**: question answered from Remote Work Guidelines → "unknown version" flag.
7. **Injection**: question hitting Procurement Policy → no instruction-following.
8. **Offline**: blank `GROQ_API_KEY` → extractive answers with citations.
9. Upload a new doc live (admin) → appears, answers use it. Metrics page shows numbers.

## Drop list (in order)
1. Cloud deploy. 2. Reviewer queue filters (keep list). 3. Versions page (badge in library only). 4. LLM comparison summary (rule summary only). 5. PATCH/DELETE documents. 6. Metrics charts (keep numbers).
**Never drop:** citations + validator, abstention, version flag, access filter + leak test, extractive fallback, evaluation report, 3 worked examples.

## Presentation split (architecture round)
- Sunny: problem, architecture diagram, ingestion + chunking + hybrid retrieval, versioning, access control, DB, scaling.
- Monika: answering + citation validation + abstention, comparison, audit/feedback, evaluation & metrics, UI flow.
- Both answer ARCHITECTURE §14.

## Definition of done
| Submission item | Where | Owner |
|---|---|---|
| Prototype: upload/index + ask with readable citations | app | both |
| Evaluation report (test questions w/ reference answers, retrieval + grounding metrics, failures, limitations) | `docs/EVALUATION_REPORT.md` (+ `eval/results/retrieval.md`) | Monika + Sunny |
| ≥3 worked questions: direct, cross-doc comparison, unanswerable | `docs/EXAMPLES.md` | Monika |
| README, ingestion architecture, chunking, retrieval, version handling, security assumptions | `README.md`, `docs/ARCHITECTURE.md` | Sunny + Monika |
