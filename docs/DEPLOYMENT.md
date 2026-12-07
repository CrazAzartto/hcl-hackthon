# Deployment — Vercel (UI + API) + Neon Postgres

One Vercel project serves everything from one URL:

```mermaid
flowchart LR
  B[Browser] -->|/, /ask, /library ...| S[Vercel static files<br/>frontend/dist]
  B -->|/api/*| F[Vercel Python function<br/>api/index.py → FastAPI backend/app]
  F --> N[(Neon Postgres)]
  F -.optional.-> G[Groq LLM API]
```

| Piece | Where | Why |
|---|---|---|
| React app | Vercel static hosting (`npm run build --prefix frontend` → `frontend/dist`) | CDN, free, no server |
| FastAPI | Vercel Python function `api/index.py` (rewrite `/api/*`) | Same origin → no CORS, one URL to demo |
| Database | Neon Postgres (Vercel → Storage) | Serverless disk is wiped on every cold start; Neon keeps users, documents, audit log, feedback |
| LLM | Groq (optional) | Without a key, answers use the extractive fallback |

Files: `vercel.json` (build + rewrites + function settings), `api/index.py` (entry point), root `requirements.txt`
(lean Python deps for Vercel only — local dev still uses `backend/requirements.txt`).

## Limits of this deployment (say these honestly)
- **Keyword retrieval only (BM25).** The MiniLM embedding model + PyTorch are far over Vercel's function size
  limit, so `DISABLE_EMBEDDINGS=true`. Hybrid retrieval runs locally; the API contract is identical.
- **Cold start** ≈ a few seconds. The very first start also seeds the database (12 documents).
- **Uploaded original files** are stored in `/tmp` and disappear; their text and chunks are in Postgres, so
  search/answers keep working. Each warm instance keeps its own BM25 index in memory, so a new upload is
  visible on other instances after they restart (P2: rebuild the index from a DB version counter).

## Steps (≈ 10 minutes)
1. **Import the repo**: vercel.com → Add New → Project → import `CrazAzartto/hcl-hackthon`.
   - Root Directory: **repository root** (leave empty). Framework preset: **Other**.
   - Build/Output settings come from `vercel.json` — don't override them.
2. **Add the database**: Project → Storage → Create → **Neon** (free) → connect to this project for
   Production + Preview. This adds `DATABASE_URL`, `DATABASE_URL_UNPOOLED` and others automatically.
3. **Environment variables**: Project → Settings → Environment Variables — paste the block below
   (Vercel accepts a pasted `.env` block), for Production and Preview.
4. **Deploy** (Deployments → Redeploy if it was already built before the variables were set — `VITE_*`
   values are baked in at build time).
5. **Check**: open `https://<your-project>.vercel.app/api/health` → `"db":"ok","documents":12`.
   Then sign in at `https://<your-project>.vercel.app` with `emp1 / emp123`, `aud1 / aud123` or `admin / admin123`.

## Environment variables

```env
# --- Backend (runtime) ---
# Required. Generate a fresh one — never reuse the local value:
#   python -c "import secrets; print(secrets.token_urlsafe(48))"
JWT_SECRET=<paste-generated-secret>
DISABLE_EMBEDDINGS=true
AUTO_SEED=true
UPLOAD_DIR=/tmp/uploads
MODELS_CACHE=/tmp/models_cache
FRONTEND_ORIGIN=https://<your-project>.vercel.app
# Optional — without it answers are extractive ("Closest matching text"). Key from console.groq.com
GROQ_API_KEY=
GROQ_MODEL=llama-3.3-70b-versatile
GROQ_FALLBACK_MODEL=llama-3.1-8b-instant
LLM_TIMEOUT_S=8

# --- Frontend (build time) ---
VITE_API_URL=/api
VITE_USE_MOCKS=false

# --- Database: set automatically by the Neon integration (step 2). Only if you connect Neon manually: ---
# DATABASE_URL=postgresql://<user>:<password>@<host>/<db>?sslmode=require
# DATABASE_URL_UNPOOLED=postgresql://<user>:<password>@<direct-host>/<db>?sslmode=require
```

| Variable | Needed | Used by | Notes |
|---|---|---|---|
| `JWT_SECRET` | **yes** | `auth.py` | ≥ 32 random chars; a weak value logs a warning |
| `DATABASE_URL` / `DATABASE_URL_UNPOOLED` | **yes** (auto) | `db.py` | Unpooled is preferred when present; `postgres://` URLs are converted to the psycopg driver |
| `DISABLE_EMBEDDINGS` | **yes** = `true` | `embeddings.py` | Model not installed on Vercel |
| `AUTO_SEED` | **yes** = `true` | `api/index.py` → `seed.seed_if_empty()` | Seeds only when there are no users; never drops data |
| `UPLOAD_DIR` | **yes** = `/tmp/uploads` | `ingest.py` | Only `/tmp` is writable on Vercel |
| `VITE_API_URL` | **yes** = `/api` | `client.ts` | Same origin |
| `VITE_USE_MOCKS` | **yes** = `false` | `client.ts` | |
| `GROQ_API_KEY` | optional | `llm_client.py` | Enables LLM answers with validated citations |
| `FRONTEND_ORIGIN` | optional | CORS in `main.py` | Same origin, so only matters if the UI is hosted elsewhere |

## Reset the hosted demo data
From your laptop (needs `psycopg`, in `backend/requirements.txt`), pointing at the Neon **direct** URL:
```powershell
cd backend; $env:DATABASE_URL="<DATABASE_URL_UNPOOLED from Vercel>"; $env:DISABLE_EMBEDDINGS="true"; python -m app.seed
```
This drops and recreates all tables (users, documents, audit log) and re-ingests the corpus.
