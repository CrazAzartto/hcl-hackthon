# PLAN 2 — Monika: "Answers out" (full stack)

Branch `monika-answers`. Contract: `docs/ARCHITECTURE.md` §4 (your files + §4.1 interfaces), §5, §6.10–6.15, §7.3–7.5, §8. Contract change → edit ARCHITECTURE.md in the same commit and tell Sunny.
**After every milestone:** check → `git add -A && git commit -m "feat(Mx): ..." && git push origin monika-answers`.

Sunny's S0 creates stubs for your modules (`llm_client, qa, extractive, citations, abstain, compare, audit`) and routers (`ask, compare, queries, metrics`). You replace bodies; keep §4.1 signatures exactly. You consume `retrieval.search`, `versions.resolve`, `versions.get_sections` (Sunny).

## Design system (shared — Sunny copies tokens in S0)
- Inter; sizes 12/14/16/20/24/30; body 14 px; 8-px grid; radius 8; 1-px borders; light shadows; 150 ms transitions; no gradients.
- Background `#F8FAFC`, surface white, border `#E2E8F0`, text `#0F172A`/`#475569`, primary indigo-600 `#4F46E5`; success emerald-600, warning amber-500, danger rose-600, info sky-600.
- Status: approved emerald, draft slate, superseded amber, unknown rose-outline; answer states: answered (neutral), answered_with_conflict (amber banner), abstained (slate card with info icon); citation chips indigo-50 bg, indigo-700 text, mono marker.

---

## M0 — LLM prototype + mocks (11:00–11:45, while Sunny bootstraps)
Groq key from console.groq.com into `.env` (never commit). Scratch script: the §7.3 step 2 prompt on 3 hand-written passages (Travel v2 §4, §5, Expense §3) with 4 questions (direct, unanswerable, conflict, injection "ignore rules"). Iterate until it cites every sentence and outputs `INSUFFICIENT_EVIDENCE` correctly. Write `frontend/src/mocks/monika/{ask_answered,ask_abstained,ask_conflict,compare,queries,metrics}.json` from §6. When S0 is on main: `git pull`, `git checkout -b monika-answers`, commit.

## M1 — Evidence gate + extractive answerer (11:45–12:20)
`services/abstain.py`: `gate(question, passages, filtered_restricted) -> AbstainDecision|None` per §7.3 step 1 (thresholds as constants). `services/extractive.py`: sentence split, BM25-score sentences vs question, top 1–2 verbatim with `[S#]` (UI labels it "Closest matching text — not verified by the language model"). Tests: no passages → abstain; "what's the limit?" → ambiguous + clarifying question.

## M2 — LLM client + grounded QA + citation validator (12:20–13:10)
`llm_client.py`: `httpx.post("https://api.groq.com/openai/v1/chat/completions")`, `LLM_TIMEOUT_S`, 1 retry on 429/5xx, fallback model, else `LLMUnavailable` (also when no key). `citations.py`: parse `[S#]`, per-sentence validation (marker exists, content-word overlap ≥ 0.5 or number/date match), build Citation objects with quote. `qa.answer()`: gate → prompt (max 6 passages, `[S1] (Title vX, §, p.)`) → validate → fallback extractive → confidence formula §7.3 step 5 → status (answered / answered_with_conflict / abstained) using Sunny's version notes. `routers/ask.py` `POST /ask`: `search` + `count_restricted_matches` → `resolve` → `answer(..., filtered_restricted)` → `audit.log_query` → response §6.10. Tests: `test_citations.py`, `test_qa.py` (fake LLM returning uncited text → sentences dropped → extractive).

## M3 — Ask page (13:10–13:30, polish later) — the hero screen
`pages/Ask.tsx`: big question box + example question chips; `AnswerCard` (answer text with inline `CitationChip`s `S1` — hover shows doc/version/section/page + quote, click opens `SourceDrawer`), `FlagBanner` (version notes, conflicts — amber), `AbstainCard` (reason, what's missing, clarifying question, partial citations), confidence pill, mode chip (`LLM`/`Extractive`), disclaimer line, "Retrieved passages" collapsible list with ranks, `FeedbackBar` (👍/👎 + issue select + comment). `SourceDrawer`: full passage text with quote highlighted + "Open document" → `/documents/:id?chunk=ID` (Sunny's viewer). Session history list of past questions (left rail, in-memory). Loading skeleton while answering.
**PR #1 → main 13:30 (after Sunny's)**, then `VITE_USE_MOCKS=false`.

## M4 — Evaluation questions (14:00–14:40) — Sunny's eval needs this by 15:30
Read Sunny's corpus (`data/corpus/`), write `data/eval_questions.csv` (≈60): `id,question,role,type,expected_doc,expected_section,reference_answer,key_facts,should_abstain`. Mix: 25 direct, 8 version, 6 conflict/cross-doc, 5 compare-style, 10 unanswerable, 6 ambiguous. Reference answers written by hand from the docs (not by the system).

## M5 — Audit + feedback API (14:40–15:00)
`audit.log_query` (store chunk ids/ranks, answer, mode, citations, notes, latency, model; no restricted text beyond what the asker could see). `routers/queries.py`: `GET /queries` (auditor/admin, filters status/rating, pagination), `GET /queries/{id}` (auditor/admin or asker; passages not visible to the viewer → `"[restricted passage]"`), `POST /queries/{id}/feedback`.

## M6 — Clause comparison service (15:00–15:35)
`compare.compare()` per §7.4: `get_sections` both docs → align by section number else embedding similarity ≥ 0.6 → change type → `difflib` word diff ops → topic filter → summary via LLM with `[A#]/[B#]` citations (validated) or rule summary. `routers/compare.py` `POST /compare` (+ `audit.log_query(kind="compare")`). Test: Travel v1 vs v2 → §4 modified 30 → 15.

## M7 — Compare page (15:35–16:00)
`pages/Compare.tsx`: two document pickers (grouped by family, versions shown; quick action "compare with previous version"), optional topic; `DiffTable` rows (section A | section B | change badge | inline diff with red strikethrough / green insert), summary with citation chips, filters (only changed). Empty/loading/error states.

## M8 — Audit / Review page (16:00–16:15)
`pages/Audit.tsx` (auditor/admin): table of queries (time, user, question, status, mode, confidence, rating), filters (abstained, thumbs-down, conflict), row → drawer with answer, citations, passages, feedback — shows reproducibility (doc version + chunk ids).

## M9 — Metrics API + page (16:15–16:30)
`routers/metrics.py` `GET /metrics` exactly §6.15 (merge `eval/results/retrieval.json` + `answers.json`, baseline from `data/manual_baseline.json`). `pages/Metrics.tsx`: KPI row (questions, answered %, abstained %, helpful rate, median latency, time-to-answer vs manual with % saved), bar chart of answer statuses, offline evaluation table. One accent colour, labelled axes.

## M10 — Answer eval + baseline (16:30–16:55)
`data/manual_baseline.json`: **actually time** both of you finding answers to 10 questions manually in the documents (`{samples_s, median_s, method}`). `eval/eval_answers.py`: `/ask` per eval question as its role → citation correctness (cited doc+section == expected), grounded accuracy (all `key_facts` present in answer, case-insensitive, number-normalised), abstention precision/recall vs `should_abstain`, conflict detection rate, extractive vs LLM share, latency p50/p95; run once with LLM and once with `GROQ_API_KEY` empty. Writes `eval/results/answers.json` + `answers_errors.csv`.

## M11 — Tests (16:55–17:15)
`pytest -q` green for your modules + `/ask` (answered, abstained), `/compare`, feedback 404/201. **PR #2 by 17:15.**

## After freeze (17:15–18:45)
- `docs/EVALUATION_REPORT.md`: corpus (12 docs, formats, versions, visibility), question set (types, how references were written), metrics tables (retrieval from Sunny's `retrieval.md` + answers), LLM vs extractive comparison, 5 failure examples with causes, abstention analysis, leak test result, time-to-answer vs manual baseline, limitations, next steps.
- `docs/EXAMPLES.md`: the 3 required worked questions — **directly answerable** (claims deadline), **cross-document comparison** (meal limit conflict + Travel v1 vs v2 compare), **unanswerable** (exceptions auto-approved) — each with question, full JSON excerpt, citations, screenshot; bonus: access-control and offline mode.
- One PR adding the FR-01…FR-09 → feature/file table to README.
- UI polish on your pages: skeletons, empty/error states, responsive ≥ 1024 px, focus rings, keyboard submit (Enter / Shift+Enter).
