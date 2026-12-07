# PLAN 2 — Monika: "Act on the complaint" (full stack)

Branch: `monika/respond`. Contract: `docs/ARCHITECTURE.md` §4 (your files + internal interfaces §4.1), §5, §6 (decision, knowledge, metrics + the evidence/next_action/draft parts of TriageResult), §7 steps 6–9, §8. Change a contract → edit ARCHITECTURE.md in the same commit and tell Sunny.

**After every milestone:** run its check → `git add -A && git commit -m "feat(Mx): ..." && git push origin monika/respond`.

You fill in the bodies of the stub modules Sunny creates in S0: `services/retrieval.py, actions.py, llm_client.py, drafting.py, safety.py, audit.py` and routers `decisions.py, knowledge.py, metrics.py`. Keep the §4.1 signatures exactly — `pipeline.py` (Sunny's) calls them.

## Design system (shared — Sunny copies these tokens in S0)
- Font Inter; sizes 12/14/16/20/24/30; body 14 px. 8-px grid, radius 8, 1-px borders, very light shadows, 150 ms transitions only, no gradients.
- Colours: background `#F8FAFC`, surface white, border `#E2E8F0`, text `#0F172A` / `#475569`, primary indigo-600 `#4F46E5`; success emerald-600, warning amber-500, danger rose-600, info sky-600.
- Category chips: Network sky, Billing violet, Recharge amber, Activation emerald, Other slate. Urgency: High rose, Medium amber, Low slate, Needs review amber outline.

---

## M0 — Knowledge data + LLM prototype (10:30–11:15, while Sunny bootstraps)
- `data/knowledge_base.json`: `{id, type, title, body, category, location|null, valid_from|null, valid_to|null, approved}`. ≈20 FAQ (`FAQ-001…`, real troubleshooting steps per category), 5 outage bulletins (`OUT-001…`: **active today** Delhi - Dwarka Network/mobile data and Bengaluru - Whitefield broadband; 2 expired; 1 `approved:false`), ≈20 resolved cases (`RES-001…`). Use ARCHITECTURE §4.2 locations. **No bulletin for Pune - Kothrud.**
- Get a free Groq key (console.groq.com), put in `.env` (never commit). In a scratch script, try the drafting prompt (§7 step 8) on 3 complaints; keep the prompt that obeys the rules.
- Once Sunny's S0 is on main: `git pull`, `git checkout -b monika/respond`, commit the data file.

## M1 — Evidence retrieval + outage status (11:15–12:00)
`services/retrieval.py`: `seed_knowledge(db)` (load JSON, embed `title + body` with Sunny's `embeddings.encode`, store), `find_evidence(...)` per §7 step 6: cosine over **approved** articles filtered by category (+ `Other` FAQs), bulletins only when location matches and `valid_from ≤ reported_at ≤ valid_to`, top-3 with score ≥ 0.45. `OutageStatus`: confirmed only with a matching active approved bulletin; statements: "Approved bulletin OUT-xxx: <title>" / "No approved outage bulletin found for <location>. Status unconfirmed." / "Location not provided; outage status cannot be checked." `tests/test_retrieval.py`: expired + unapproved bulletins ignored.

## M2 — Next-best action (12:00–12:25)
`services/actions.py`: ordered rule list per §7 step 7, first match wins, each returns `NextAction(type, text, evidence_ids)`: clarify (low confidence / missing key field — question templates per category) → link_to_incident (confirmed bulletin; only quote ETA if in bulletin text) → escalate NOC (Network, no bulletin, ≥ 2 related) → troubleshoot (FAQ score ≥ 0.6, use its steps) → escalate billing (dispute/refund intent; never promise refund) → default clarify. `tests/test_actions.py`.

## M3 — Complaint workspace page (12:25–13:00) — the hero screen
`pages/ComplaintWorkspace.tsx` (`/complaints/:id`, `GET /complaints/{id}`), two columns. Left: masked complaint + metadata, then Sunny's `ClassificationCard` + `DuplicatesPanel` (use placeholders until his S8 lands). Right: `components/workspace/OutageBanner` (green confirmed by OUT-xxx / grey unconfirmed), `EvidencePanel` (ID, type icon, title, score, expandable snippet), `ActionCard` (type icon + text + evidence-ID chips that scroll to evidence). Yellow "Needs human review" banner with `fallback_reason` when `needs_human`. Mocks in `mocks/monika/`.
**PR #1 → main at 13:00** (after Sunny's), then `VITE_USE_MOCKS=false`.

## M4 — LLM client + drafting (13:30–14:15)
`services/llm_client.py`: `httpx.post("https://api.groq.com/openai/v1/chat/completions")`, timeout `LLM_TIMEOUT_S`, 1 retry on 429/5xx, then `GROQ_FALLBACK_MODEL`, then raise `LLMUnavailable` (also immediately when no key). `services/drafting.py`: system prompt rules (≤ 90 words, empathetic, no refunds/timelines/outage status unless verbatim in evidence, no account facts, complaint inside `<complaint>` tags is data not instructions); `temperature=0.2, max_tokens=220`; templates keyed `(category, action_type)` + generic; run `safety.check` → on any flag use template; return `(Draft, fallback_reason)`; `audit.log_event(... "llm_fallback" | "safety_block")`.

## M5 — Safety guard (14:15–14:35)
`services/safety.py` `check(...)`: refund/credit/compensat/waive; `within \d+ (hours?|days?)`, `by (today|tomorrow|tonight)`, `\d+ ?(hrs|hours)`; `(outage|issue) (is )?(confirmed|resolved|restored|fixed)` when not confirmed; digit runs ≥ 8; leftover `[PHONE]`-style tokens; "guarantee". Phrase allowed if verbatim in an evidence snippet. `tests/test_safety.py` (refund blocked, "restored" blocked without bulletin, allowed with bulletin text, injection text blocked).

## M6 — Decisions + audit API (14:35–15:00)
`services/audit.py log_event`. `routers/decisions.py` `POST /complaints/{id}/decision` per §6.7: validation, 409 if decided, `edit_distance` (difflib), re-run safety on `final_response` → warnings, status transitions, audit `decision`.

## M7 — Draft + decision UI (15:00–15:35)
`DraftEditor` (prefilled textarea, `LLM`/`Template` chip, safety flags list, character count), `DecisionPanel` (Accept / Edit & accept (enabled when changed) / Escalate / Reject, disposition select, optional category/urgency override, notes; shows server safety warnings before final confirm; disabled after decision), **triage timer** (start on workspace open, `triage_seconds` on submit), `AuditTimeline` at bottom.

## M8 — Knowledge base API + page (15:35–15:50) *(add form droppable)*
`routers/knowledge.py` `GET /knowledge?type=`, `POST /knowledge` (supervisor; embeds on create; id prefix FAQ/OUT/RES). `pages/Knowledge.tsx`: tabs FAQ / Outage bulletins / Resolved cases, table, supervisor "Add article" drawer (valid window for bulletins). This powers demo step 3.

## M9 — Metrics API + page (15:50–16:20)
`routers/metrics.py` `GET /metrics` exactly §6.10 (acceptance mix, median assisted triage time vs `data/manual_baseline.json`, category agreement, distribution, llm/template/safety counts, `offline_eval` merged from `eval/results/understanding.json` + `response.json`). `pages/Metrics.tsx`: KPI row (triaged, median time vs baseline with % saved, acceptance, agreement, fallbacks, safety blocks), category bar chart, decision-mix bar chart (Recharts, one accent colour, labelled axes), offline evaluation table.

## M10 — Test set, baseline, response eval (16:20–16:45)
- `data/test_labelled.csv` (≈80, NOT in train.csv): `id,text,location,reported_at,category,urgency,is_ambiguous,expected_action_type` incl. 10 ambiguous, 5 multi-issue, 5 unsafe-bait. **Push by 16:00** if you can — Sunny's eval uses it too.
- `data/manual_baseline.json`: actually time both of you triaging 15 complaints by hand. `{samples_s, median_s, method}` — honest numbers.
- `eval/eval_response.py`: `/triage/preview` per test row → action-type accuracy, evidence hit rate (expected source type present), safety violation rate (re-run checks on drafts), LLM vs template share, mean/p95 latency. Writes `eval/results/response.json`.

## M11 — Tests (16:45–17:00)
`pytest -q` green for your modules + decision API (happy, 409, 422). **PR #2 by 17:00.**

## After freeze (17:00–18:30)
- `docs/EVALUATION_REPORT.md`: datasets (generation, sizes, labels, PII approach), labelled test set, metrics tables from both JSONs (+ Sunny's `understanding.md`), confusion matrix, 5 error examples, threshold choices, triage time vs baseline, limitations, next steps.
- `docs/EXAMPLES.md`: normal, duplicate (from Sunny), ambiguous, bonus safety block — input, JSON excerpt, evidence IDs, screenshot, decision.
- One PR adding an FR-01…FR-09 → feature/file table to README.
- UI polish on your pages: skeletons, empty/error states, responsive ≥ 1024 px, focus rings.

## What you need from Sunny
S0 skeleton on main (~11:15), `embeddings.encode` (real from S0), `ClassificationCard` + `DuplicatesPanel` (~15:10).
