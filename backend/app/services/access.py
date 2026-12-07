"""Document-level access control (FR-07). Applied BEFORE retrieval. Owner: Nisarg (Member 4 – Version Management & Compliance)."""
from app.models import User

_VISIBLE = {
    "employee": {"public", "internal"},
    "auditor": {"public", "internal", "restricted"},
    "admin": {"public", "internal", "restricted"},
}


def allowed_visibilities(user: User) -> set[str]:
    """employee: {public, internal}; auditor/admin: + {restricted}. Unknown role → public only."""
    return set(_VISIBLE.get(user.role, {"public"}))


def can_view(user: User, visibility: str) -> bool:
    return visibility in allowed_visibilities(user)
