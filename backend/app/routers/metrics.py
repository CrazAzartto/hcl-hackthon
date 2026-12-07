"""GET /api/metrics (§6.15). Owner: Satya (Member 5 – Frontend, Evaluation & Documentation).

Auditor/admin only. Live numbers come from the audit tables; offline numbers from the eval scripts' JSON.
Definitions (kept simple so they are easy to defend):
  usage.questions      = queries of kind "ask"; usage.compare = queries of kind "compare"
  usage.answered       = ask queries with status answered (clean answers; §6.15 example: answered + with_conflict + abstained = questions)
  usage.with_conflict  = ask queries with status answered_with_conflict (counted separately, not inside answered)
  modes                = ask queries by answer_mode (llm / extractive)
  feedback             = ALL feedback rows (every vote counts, also re-votes); helpful = up / (up + down)
  latency              = /ask server latency (queries.latency_ms); p95 = nearest-rank percentile
  time_to_answer       = assisted median in seconds vs the manual baseline in data/manual_baseline.json
Medians/percentiles are computed in Python (portable: same code on SQLite and Postgres).
Missing numbers are 0 for live counters and null for files that don't exist yet.
"""
import json
import logging
import math
import statistics
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import require_role
from app.db import get_db
from app.models import Feedback, Query, User
from app.schemas import MetricsResponse

log = logging.getLogger("policylens.metrics")
router = APIRouter(tags=["metrics"])

REPO_ROOT = Path(__file__).resolve().parents[3]
EVAL_DIR = REPO_ROOT / "eval" / "results"  # module-level so tests can point them elsewhere
BASELINE_FILE = REPO_ROOT / "data" / "manual_baseline.json"

RETRIEVAL_KEYS = ("recall_at_5", "mrr", "current_version_rate")
LEAKAGE_KEYS = ("restricted_leak_rate",)
ANSWER_KEYS = ("citation_correctness", "grounded_accuracy", "abstention_precision", "abstention_recall")


# ---------- live numbers from the audit tables ----------
def _count_by(db: Session, column, *filters) -> dict[str | None, int]:
    """{value: count} for one column of the queries table, e.g. status → count."""
    rows = db.execute(select(column, func.count()).where(*filters).group_by(column)).all()
    return {value: count for value, count in rows}


def _usage_and_modes(db: Session) -> tuple[dict, dict]:
    is_ask = Query.kind == "ask"
    statuses = _count_by(db, Query.status, is_ask)
    modes = _count_by(db, Query.answer_mode, is_ask)
    kinds = _count_by(db, Query.kind)
    usage = {
        "questions": kinds.get("ask", 0),
        "answered": statuses.get("answered", 0),
        "abstained": statuses.get("abstained", 0),
        "with_conflict": statuses.get("answered_with_conflict", 0),
        "compare": kinds.get("compare", 0),
    }
    return usage, {"llm": modes.get("llm", 0), "extractive": modes.get("extractive", 0)}


def _feedback(db: Session) -> dict:
    ratings = _count_by(db, Feedback.rating)
    up, down = ratings.get("up", 0), ratings.get("down", 0)
    return {"up": up, "down": down, "helpful_rate": round(up / (up + down), 2) if up + down else 0.0}


def _ask_latencies(db: Session) -> list[int]:
    return list(db.scalars(select(Query.latency_ms).where(Query.kind == "ask", Query.latency_ms.is_not(None))))


def p95(values: list[int]) -> int:
    """Nearest-rank 95th percentile: the value 95 % of requests were at or below."""
    if not values:
        return 0
    ordered = sorted(values)
    return int(ordered[math.ceil(0.95 * len(ordered)) - 1])


# ---------- files written by the eval scripts / the manual timing ----------
def _read_json(path: Path) -> dict | None:
    """Parsed JSON object, or None if the file is missing or unreadable (never an API error)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        log.warning("could not read %s", path)
        return None
    return data if isinstance(data, dict) else None


def _number(section: object, key: str) -> float | None:
    """section[key] if it is a number, else None (handles {"skipped": "..."} and missing keys)."""
    if not isinstance(section, dict):
        return None
    value = section.get(key)
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _later(a: str | None, b: str | None) -> str | None:
    """The more recent of two ISO timestamps (either may be None)."""
    if not a or not b:
        return a or b
    try:
        return a if datetime.fromisoformat(a) >= datetime.fromisoformat(b) else b
    except (ValueError, TypeError):  # unparseable or naive-vs-aware → ISO strings still sort sensibly
        return max(a, b)


def offline_eval() -> dict | None:
    retrieval = _read_json(EVAL_DIR / "retrieval.json")
    answers = _read_json(EVAL_DIR / "answers.json")
    if retrieval is None and answers is None:
        return None
    retrieval, answers = retrieval or {}, answers or {}
    merged: dict = {"run_at": _later(retrieval.get("run_at"), answers.get("run_at"))}
    merged |= {k: _number(retrieval.get("retrieval"), k) for k in RETRIEVAL_KEYS}
    merged |= {k: _number(retrieval.get("leakage"), k) for k in LEAKAGE_KEYS}
    merged |= {k: _number(answers.get("summary"), k) for k in ANSWER_KEYS}
    return merged


def manual_baseline_s() -> float | None:
    return _number(_read_json(BASELINE_FILE), "median_s")


# ---------- endpoint ----------
@router.get("/metrics", response_model=MetricsResponse)
def metrics(db: Session = Depends(get_db), user: User = Depends(require_role("auditor", "admin"))):
    usage, modes = _usage_and_modes(db)
    latencies = _ask_latencies(db)
    median_ms = statistics.median(latencies) if latencies else 0
    return {
        "usage": usage,
        "modes": modes,
        "feedback": _feedback(db),
        "latency": {"median_ms": int(round(median_ms)), "p95_ms": p95(latencies)},
        "time_to_answer": {"assisted_median_s": round(median_ms / 1000, 2),
                           "manual_baseline_median_s": manual_baseline_s()},
        "offline_eval": offline_eval(),
    }
