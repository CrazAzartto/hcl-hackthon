# PLAN 1 — Sunny Kumar: "Understand the complaint" (full stack)

Branch: `sunny/understand`. Contract: `docs/ARCHITECTURE.md` §4 (your files + internal interfaces), §5, §6, §7 steps 1–5 and 10. Change a contract → edit ARCHITECTURE.md in the same commit and tell Monika.

**After every milestone:** run its check → `git add -A && git commit -m "feat(Sx): ..." && git push origin sunny/understand`.

Backend stack: Python 3.11, FastAPI, SQLAlchemy 2, Pydantic v2 + pydantic-settings, scikit-learn, joblib, numpy, sentence-transformers, httpx, PyJWT, passlib[bcrypt], pytest.
Frontend stack: React 18 + Vite + TS, Tailwind, react-router-dom, @tanstack/react-query, recharts, lucide-react, clsx.

---

## S0 — Bootstrap BOTH skeletons → `main` (10:30–11:15) — Monika waits on this, be quick
Backend:
- `backend/requirements.txt` (list above), `.env.example` (`DATABASE_URL=sqlite:///./triage.db`, `JWT_SECRET`, `GROQ_API_KEY=`, `GROQ_MODEL=llama-3.3-70b-versatile`, `GROQ_FALLBACK_MODEL=llama-3.1-8b-instant`, `LLM_TIMEOUT_S=8`, `FRONTEND_ORIGIN=http://localhost:5173`), `.gitignore` (`.env`, `*.db`, `__pycache__/`, `.venv/`, `node_modules/`, `dist/`, `models_cache/`).
- `main.py` (CORS, §6 error handler incl. 422 mapping, `/api/health`, registers ALL routers), `config.py`, `db.py`, `models.py` (all §5 tables), `schemas.py` (all §6 models).
- Router files for both devs with stub endpoints returning 501 (`auth, complaints, incidents` = yours; `decisions, knowledge, metrics` = Monika's).
- `services/embeddings.py` REAL already (10 lines: MiniLM singleton, `encode`, `cosine_top_k`) — Monika's retrieval needs it.
- Stubs for every §4.1 function in Monika's modules (`retrieval, actions, llm_client, drafting, safety, audit`) returning neutral values, and `pipeline.run_triage()` wired through them.
Frontend:
- `npm create vite@latest frontend -- --template react-ts`, deps, Tailwind tokens (copy the design system from PLAN_MONIKA "Design system" — it is shared), `api/client.ts` (base `VITE_API_URL`, JWT header, §6 error → `ApiError`, `VITE_USE_MOCKS` switch reading `mocks/<owner>/*.json`), `api/types.ts` (all §6 types), `layout/AppShell` (sidebar: Queue, New complaint, Incidents, Knowledge, Metrics; top bar with LLM status dot), `components/ui/` (Button, Badge, Card, Skeleton, EmptyState, ErrorState, Toast), `App.tsx` routes with placeholder pages for all 8 routes.
- Copy `docs/` in. Push to `main`, tell Monika, `git checkout -b sunny/understand`.
- Check: `/api/health` 200, `/docs` loads, `npm run dev` shows shell with sidebar.

## S1 — PII masking + validation (11:15–11:35)
`services/pii.py`: `mask_pii(text) -> (masked, found_types)`; email → `[EMAIL]`; `(\+?91[\s-]?)?[6-9]\d{9}` → `[PHONE]`; `\b\d{4}\s?\d{4}\s?\d{4}\b` → `[ID]`; `\b(ACC|CUST|CID)[-\s]?\d{5,}\b` (i) → `[ACCOUNT]`; remaining ≥ 8 digits → `[NUMBER]`. `normalise(text)` for `text_hash`. Validation: `missing_fields`, warnings (Network without location → "Location needed to check outages"). `tests/test_pii.py` 10 cases.

## S2 — Your datasets (11:35–12:05)
Generate with Claude, then read and fix by hand. Use ARCHITECTURE §4.2 locations.
- `data/train.csv` — `text,category,intent,urgency`, ≈300 rows across Network/Billing/Recharge/Activation/Other, intents from §7 step 2, some Hinglish.
- `data/seed_complaints.json` — ≈120 `{text, channel, service, location, reported_at, customer_ref}` over last 3 days: 4 duplicate clusters (incl. **Pune - Kothrud** mobile data ×4, **Delhi - Dwarka** ×3), 2 exact duplicates, 5 "same keyword different place" decoys, 5 ambiguous, 3 multi-issue, fake phone/account numbers to show masking.
- `seed.py`: reset DB, users `agent1/agent123` (agent), `super1/super123` (supervisor), call `retrieval.seed_knowledge(db)` (Monika's), then run every seed complaint through `run_triage(persist=True)` in timestamp order.

## S3 — Classifier + urgency (12:05–12:40)
`services/classifier.py`: FeatureUnion(TF-IDF word 1–2, char_wb 3–5) → LogisticRegression(max_iter=1000, class_weight="balanced") for category; second one for intent; joblib cache; load at startup (lifespan), train if missing. `predict(text) -> Classification(category, confidence, alternatives, intent, top_terms)`; keyword overrides with reasons; `is_multi_issue` (2nd prob > 0.30). `services/urgency.py` per §7 step 3. `POST /complaints`, `POST /triage/preview`, `GET /complaints`, `GET /complaints/{id}` real (detail includes `decisions` and `audit` read from DB). Check: curl illustrative example.

## S4 — New complaint + Queue pages (12:40–13:00, polish later)
- `pages/NewComplaint.tsx`: textarea with counter (10–2000), channel, service, location (datalist from §4.2), reported_at (default now), customer_ref; inline validation; **Preview** (`/triage/preview`, inline summary) and **Submit** (`POST /complaints` → navigate `/complaints/:id`); show missing_fields/warnings and a "PII masked" before/after note.
- `pages/Queue.tsx`: table (ID, masked text 1 line, CategoryChip, UrgencyBadge, ConfidenceBar, duplicate icon, incident link, status, age), filters, search, pagination, needs-review + High first; skeleton/empty/error states.
- **PR #1 → main at 13:00.**

## S5 — Embeddings hardening (13:30–13:45)
Add to `services/embeddings.py`: load failure → `model_loaded=False` and TF-IDF vectors fallback. Store complaint embeddings. Pre-download the model on both laptops now (~90 MB).

## S6 — Duplicates + incidents (13:45–14:30)
`services/duplicates.py` per §7 step 5: exact (hash, 7 days) → semantic (cos ≥ 0.85, same category) → related (cos ≥ 0.65 + same category + same location + ≤ 24 h). Top-3 with `reasons`. Join/create incident, update count/last_seen, attach active bulletin id (ask Monika's `retrieval` for a helper or query `knowledge_articles` directly). Thresholds as constants. `tests/test_duplicates.py`: paraphrase same place = match; same words other city = none.

## S7 — Confidence gate (14:30–14:40)
In `pipeline.py`: `needs_human` + `needs_clarification` if conf < 0.60, margin < 0.15, < 6 words, multi-issue, or safety block flag from drafting. Set `fallback_reason` text.

## S8 — Triage components for Monika's workspace (14:40–15:10)
`components/triage/ClassificationCard.tsx` (category chip, ConfidenceBar ≥0.8 green / 0.6–0.8 amber / <0.6 red, alternatives, intent, top terms, urgency + reasons), `UrgencyBadge.tsx`, `ConfidenceBar.tsx`, `DuplicatesPanel.tsx` (matches with similarity %, reasons chips, link to complaint, incident chip). Props = the §6 types. Tell Monika when pushed; she places them in the left column of the workspace.

## S9 — Incidents (15:10–15:35)
`routers/incidents.py` (`GET /incidents`, `GET /incidents/{id}`) + `pages/Incidents.tsx` (title, category, location, count, status, bulletin badge confirmed/unconfirmed) + detail with member complaints and similarity.

## S10 — Auth + Login (15:35–16:00) *(droppable → fixed demo user)*
`auth.py` bcrypt + JWT HS256 8 h, `get_current_user`, `require_role`; protect all routers except health/login (tell Monika to add `Depends(require_role("supervisor"))` on knowledge POST + metrics). `pages/Login.tsx` centred card with demo creds hint; token in sessionStorage; 401 → /login; hide supervisor items for agents.

## S11 — Duplicate eval (16:00–16:30)
`data/duplicate_pairs.csv` (≈40: `query_text,location,reported_at,expected_match_seed_index|none,kind` with paraphrase / exact / same_keyword_diff_place / unrelated). `eval/eval_understanding.py`: calls `/triage/preview` on Monika's `data/test_labelled.csv` + your pairs → category accuracy, macro-F1, confusion matrix, high-impact misclassifications (High Network predicted otherwise), urgency accuracy, ambiguous recall (`needs_human`), duplicate precision@3 / recall@3. Writes `eval/results/understanding.json` + `understanding.md` (table + 3 error examples). Tune thresholds if needed and update ARCHITECTURE §7.

## S12 — Tests (16:30–17:00)
`pytest -q` green for your modules + API: happy path, 422, 401. Prompt-injection complaint doesn't change category logic. **PR #2 by 17:00.**

## After freeze
`README.md` setup section (venv, `pip install -r`, `.env`, `python -m app.seed`, `uvicorn`, `npm i && npm run dev`, demo creds), test from a clean clone on Monika's laptop, fix demo-script bugs, give Monika the duplicate example for EXAMPLES.md.

## What you need from Monika
`data/knowledge_base.json` + real `retrieval.seed_knowledge` (~11:15–12:30) — until then the stub seeds nothing, which is fine. `data/test_labelled.csv` by 16:00.
