"""Vercel serverless entry point: serves the FastAPI backend (backend/app) under /api.

vercel.json rewrites every /api/* request here; FastAPI still sees the original path (/api/ask, ...),
which matches the routers' /api prefix. The React app is a separate Vercel project (frontend/),
pointed here with VITE_API_URL=https://<this-deployment>/api.
Local development does NOT use this file — run uvicorn from backend/ as before.
"""
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.config import settings  # noqa: E402
from app.main import app  # noqa: E402,F401  (Vercel looks for a module-level `app`)

if settings.auto_seed:
    # Done at import (not in FastAPI lifespan) so it also runs on serverless cold starts.
    from app.seed import seed_if_empty  # noqa: E402

    try:
        if seed_if_empty():
            logging.getLogger("policylens").info("Seeded demo users and the 12-document corpus.")
    except Exception:  # noqa: BLE001 — never block start-up; /api/health will show 0 documents
        logging.getLogger("policylens").exception("Auto-seed failed")

if settings.admin_password:
    from app.seed import apply_admin_password  # noqa: E402

    try:
        if apply_admin_password():
            logging.getLogger("policylens").info("Admin password updated from ADMIN_PASSWORD.")
    except Exception:  # noqa: BLE001
        logging.getLogger("policylens").exception("Applying ADMIN_PASSWORD failed")
