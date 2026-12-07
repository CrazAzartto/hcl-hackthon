# Deployment — Vercel (2 projects) + Neon Postgres

| | URL | Vercel project | Deployed from |
|---|---|---|---|
| **Web app** | https://policylens-web-neon.vercel.app | `policylens-web` | `frontend/` |
| **API** | https://policylens-api.vercel.app/api (health: `/api/health`) | `policylens-api` | repo root |
| **Database** | Neon Postgres `policylens-db` (free) | connected to `policylens-api` | — |

```mermaid
flowchart LR
  B[Browser] -->|HTML/JS| W[policylens-web<br/>Vite static build]
  B -->|fetch VITE_API_URL /api/*| A[policylens-api<br/>api/index.py → FastAPI backend/app]
  A --> N[(Neon Postgres)]
  A -.optional.-> G[Groq LLM API]
```

Demo users (seeded automatically): `emp1 / emp123` (employee), `aud1 / aud123` (auditor), `admin / admin123` (admin).

## Why this shape
- **Two projects**: the UI is static files on Vercel's CDN; the API is one Python serverless function.
  The UI calls the API by URL (`VITE_API_URL`), and the API allows that origin (`FRONTEND_ORIGIN`, CORS).
- **Neon Postgres**: a serverless function's disk is read-only and wiped on cold start, so SQLite can't
  keep users, documents, the audit log or feedback. `db.py` converts Neon's `postgres://` URL to the psycopg
  driver and prefers the direct (unpooled) connection.
- **Auto-seed**: on a cold start with `AUTO_SEED=true`, `seed.seed_if_empty()` takes a Postgres advisory lock,
  creates tables, and loads demo users + the 12-document corpus only if there are no users. It never drops data.

## Limits (say these honestly)
- **Keyword retrieval only (BM25).** MiniLM + PyTorch are far over Vercel's function size limit, so
  `DISABLE_EMBEDDINGS=true` and the root `requirements.txt` omits sentence-transformers. Local runs keep hybrid retrieval.
- **LLM on (Groq gpt-oss).** If Groq fails or no answer sentence passes the citation check, the answer falls back to extractive ("Closest matching text").
- **Cold start** takes a few seconds. Uploaded original files live in `/tmp` (lost); their text/chunks are in
  Postgres. Each warm instance keeps its own in-memory BM25 index, so a new upload appears on other
  instances after they restart.

## Environment variables

### `policylens-api` (backend, runtime)
| Variable | Value | Notes |
|---|---|---|
| `JWT_SECRET` | random, ≥ 32 chars | generated with `secrets.token_urlsafe(48)`; never reuse the local one |
| `DATABASE_URL`, `DATABASE_URL_UNPOOLED` | set by the Neon integration | connect with **Custom Prefix = `DATABASE`** |
| `DISABLE_EMBEDDINGS` | `true` | model not installed on Vercel |
| `AUTO_SEED` | `true` | seeds an empty DB on cold start |
| `UPLOAD_DIR` | `/tmp/uploads` | only `/tmp` is writable |
| `MODELS_CACHE` | `/tmp/models_cache` | unused while embeddings are off |
| `LLM_TIMEOUT_S` | `8` | |
| `FRONTEND_ORIGIN` | `https://policylens-web-neon.vercel.app` | CORS — must equal the web app URL exactly |
| `GROQ_API_KEY` | *(optional, set)* | from console.groq.com → enables LLM answers |
| `ADMIN_PASSWORD` | *(recommended)* your own strong value | replaces the public demo `admin123` on start-up (admin can upload, delete and change visibility) |
| `ASK_RATE_PER_MIN` | `20` (default) | per-user limit on `/ask` + `/compare` (protects the Groq quota); `0` = off |
| `GROQ_MODEL` / `GROQ_FALLBACK_MODEL` | `openai/gpt-oss-120b` / `openai/gpt-oss-20b` | Llama 3.x models were shut down by Groq (2026-08-16) |

### `policylens-web` (frontend, build time — redeploy after changing)
| Variable | Value |
|---|---|
| `VITE_API_URL` | `https://policylens-api.vercel.app/api` |
| `VITE_USE_MOCKS` | `false` |

## Redeploy (CLI, from a machine logged in with `vercel login`)
On Windows PowerShell use `npx.cmd` (script execution is disabled on some machines).
```powershell
npx.cmd vercel@latest deploy --prod --yes
```
Backend: run it in the repo root. Frontend: run it inside `frontend/`. Each folder is linked to its project by `.vercel/` (git-ignored).
Add a variable: `npx.cmd vercel@latest env add NAME production` (then redeploy).

## Reset the hosted demo data
Drops and recreates all tables, then re-seeds. From `backend/`, with the Neon **unpooled** URL (Vercel → policylens-api → Settings → Environment Variables):
```powershell
$env:DATABASE_URL="<DATABASE_URL_UNPOOLED>"; $env:DISABLE_EMBEDDINGS="true"; python -m app.seed
```
