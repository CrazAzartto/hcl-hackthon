# PLAN 1 — Sunny Kumar: "Documents in" (full stack)

Branch `sunny-documents`. Contract: `docs/ARCHITECTURE.md` §4 (your files + §4.1 interfaces), §5, §6.1–6.9, §7.1–7.2, §8, §9. Contract change → edit ARCHITECTURE.md in the same commit and tell Monika.
**After every milestone:** check → `git add -A && git commit -m "feat(Sx): ..." && git push origin sunny-documents`.

Backend deps (`backend/requirements.txt`): fastapi, uvicorn[standard], sqlalchemy>=2, pydantic>=2, pydantic-settings, python-multipart, pypdf, python-docx, rank-bm25, sentence-transformers, numpy, httpx, pyjwt, passlib[bcrypt], pytest. Data-only: fpdf2 (corpus PDFs).
Frontend: React 18 + Vite + TS, Tailwind, react-router-dom, @tanstack/react-query, recharts, lucide-react, clsx.

---

## S0 — Bootstrap both skeletons → `main` (11:00–11:45) — Monika waits on this
Backend: `.env.example` (`DATABASE_URL=sqlite:///./policy.db`, `JWT_SECRET`, `GROQ_API_KEY=`, `GROQ_MODEL=llama-3.3-70b-versatile`, `GROQ_FALLBACK_MODEL=llama-3.1-8b-instant`, `LLM_TIMEOUT_S=8`, `FRONTEND_ORIGIN=http://localhost:5173`, `UPLOAD_DIR=./uploads`); `.gitignore` (`.env`, `*.db`, `uploads/`, `__pycache__/`, `.venv/`, `node_modules/`, `dist/`, `models_cache/`); `main.py` (CORS, §6 error handler incl. 422 mapping, `/api/health`, registers ALL routers), `config.py`, `db.py`, `models.py` (all §5), `schemas.py` (all §6); router files for both devs (Monika's return 501); `services/embeddings.py` real (MiniLM singleton, `encode`); stubs with exact §4.1 signatures for `retrieval.search` (returns []), `versions.resolve`, `versions.get_sections`, `access.allowed_visibilities`, and empty files for ALL of Monika's service modules in ARCHITECTURE §4 (`llm_client, qa, extractive, citations, abstain, compare, audit`) with `qa.answer` (extractive from passage 1 or abstain), `compare.compare` (empty), `audit.log_query` (no-op returning 0).
Frontend: Vite TS app, Tailwind tokens (design system in PLAN_MONIKA — shared), `api/client.ts` (`VITE_API_URL`, JWT, §6 error → `ApiError`, `VITE_USE_MOCKS` reading `mocks/<owner>/`), `api/types.ts` (all §6), `layout/AppShell` (sidebar: Ask, Compare, Library, Upload*, Audit*, Metrics*; top bar: user + role, LLM status dot from `/health`), `components/ui/` (Button, Badge, Card, Input, Select, Skeleton, EmptyState, ErrorState, Toast, Drawer), `App.tsx` with placeholder pages for every route.
Copy `docs/` in. Push `main`, tell Monika "S0 on main", `git checkout -b sunny-documents`. Check: `/api/health` 200, `/docs`, `npm run dev` shows shell.

## S1 — Synthetic corpus (11:45–12:20)
`data/make_corpus.py` generates the 12 documents in ARCHITECTURE §9 into `data/corpus/` (PDF via fpdf2, DOCX via python-docx with Heading styles, TXT) + `data/corpus_manifest.json` (`file, title, family, version, effective_date, status, visibility`). Each doc 4–8 numbered sections, realistic policy wording, the exact facts in §9 (15 vs 30 days, INR 2,000 vs INR 1,500 — write `INR`, never the ₹ symbol, fpdf2 core fonts can't render it, dept-head exception approval, restricted SOPs, injection paragraph in Procurement, Remote Work with no version, Leave v4.0 effective 2027-01-01). Write content with Claude, then read it. **Push early — Monika writes eval questions from it.**

## S2 — Parsers, sections, chunker, ingest (12:20–13:00)
`services/parsers.py` (`parse(path, file_type) -> list[Page(page_no, text)]` / DOCX paragraphs with heading flag), `sections.py` (regex per §7.1 step 4 + DOCX headings → `list[Section(section, number, page_start, page_end, text)]`), `chunker.py` (section-aware, 900 chars, 150 overlap, sentence boundaries), `ingest.py` (`ingest_file(db, path, meta, user) -> Document`: validate, sha256/409, extract, metadata regex fallback, warnings, chunks, embeddings, supersede older approved same-family only if the new doc is approved and effective_date ≤ today). `routers/documents.py` `POST /documents` (admin), `GET /documents`, `GET /documents/{id}`, `GET /documents/{id}/chunks`. `seed.py`: reset DB, users `emp1/emp123` (employee), `aud1/aud123` (auditor), `admin/admin123` (admin), ingest manifest. Tests: `test_sections.py`, `test_chunker.py`.

## S3 — Hybrid retrieval (13:00–13:30)
`bm25_index.py` (build from all chunks at startup + after upload; tokenizer lower + alnum + keep numbers), `retrieval.search()` per §7.2 steps 1–2 (access filter first — stub allows all until S5; BM25 top-20 + cosine top-20 → RRF k=60 → top-k; returns Passage dicts with all fields). Check: "claims submitted" → Travel v2 §4 rank 1.
**PR #1 → main 13:30.**

## S4 — Library + Upload pages (squeeze 13:30–14:00 or right after checkpoint)
`pages/Library.tsx`: table/cards (title, family, `VersionBadge`, `StatusBadge` approved/draft/superseded/unknown, `VisibilityBadge`, effective date, sections count), filters (family, status), search, empty/loading/error. `pages/Upload.tsx` (admin): drag-and-drop, metadata form (title, family with datalist, version, effective date, status, visibility), progress, result card with sections found, warnings, superseded docs; 409/422 messages.

## S5 — Access control + auth + Login (14:00–14:40)
> **Auth part done by Monika** (branch `monika-auth`): `auth.py`, `routers/auth.py`, `pages/Login.tsx`, `auth/AuthContext.tsx`, `auth/guards.tsx`, 401 → login, nav hiding, route guards, `tests/test_auth.py`. **Sunny still owns:** `access.allowed_visibilities` enforcement in `search`, `GET /documents*`, `get_sections`; `retrieval.count_restricted_matches`; `tests/test_access.py`.

`auth.py` (bcrypt, JWT HS256 8 h, `get_current_user`, `require_role(*roles)`), `access.allowed_visibilities` (employee: public, internal; auditor/admin: + restricted), enforce in `search`, `GET /documents*`, `get_sections` (403). `retrieval.count_restricted_matches(db, query, user)` = count of restricted chunks with BM25 > 0 for the query (number only; create it as a stub returning 0 in S0). Tell Monika to add `require_role` on her audit/metrics routes. `pages/Login.tsx` (centred card, demo credential hints for 3 roles), token in sessionStorage, 401 → login, hide admin/auditor nav items. `tests/test_access.py`: employee search never returns restricted chunk ids.

## S6 — Version resolver + conflict detector (14:40–15:20)
`versions.resolve()` per §7.2 steps 3–4 (notes: `newer_version_exists`, `superseded_used`, `unknown_version`, `not_yet_effective`, `conflict`), `get_sections(db, doc_id, user)`. `tests/test_versions.py`: claims question → v2 passage kept, note about v1; meal limit → conflict note; Leave v4.0 → not_yet_effective.

## S7 — Document detail + Versions pages (15:20–15:55)
`pages/DocumentDetail.tsx`: metadata header, section outline (left), `PassageViewer` (right) showing chunk text with `?chunk=ID` highlight — Monika's citation chips link here (`/documents/:id?chunk=41`). `pages/Versions.tsx` (or tab): `/families` timeline per family with status badges.

## S8 — Remaining doc APIs (15:55–16:30)
`POST /search` (§6.9, version notes + filtered_restricted), `GET /families`, `PATCH /documents/{id}`, `DELETE /documents/{id}` (admin; rebuild BM25). Upload edge cases: empty PDF → 422, >10 MB → 422, wrong magic bytes → 422.

## S9 — Retrieval eval (16:30–16:55)
`data/leakage_questions.csv` (≈10). `eval/eval_retrieval.py`: for each row of Monika's `data/eval_questions.csv` (non-unanswerable) call `/search` as the row's role → recall@1/@5, MRR (expected_doc + expected_section match), current-version rate (no superseded passage ranked above current); for leakage rows as `employee` → leak rate (any restricted chunk id/text in response = leak) plus `/ask` check. Writes `eval/results/retrieval.json` + `retrieval.md` (table + 3 failure examples).

## S10 — Tests (16:55–17:15)
`pytest -q` green for your modules + API: upload happy/409/422, login 401, role 403. **PR #2 by 17:15.**

## After freeze
`README.md`: what it is, setup (venv, `pip install -r`, `.env`, `python data/make_corpus.py`, `python -m app.seed`, `uvicorn`, `npm i && npm run dev`), demo users, ingestion + chunking + retrieval + versions + security summary (link ARCHITECTURE). Test from a clean clone on Monika's laptop. Fix demo bugs. Pre-download MiniLM on both laptops.

## You need from Monika
`data/eval_questions.csv` by ~15:30 (for S9). Her `qa.answer` / `compare` / `audit` bodies — you only call them through `/ask` (her router).
