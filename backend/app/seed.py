"""Reset the database and create demo users. Run from backend/: python -m app.seed

S0: users only. S2 adds ingestion of data/corpus/* from data/corpus_manifest.json.
"""
from app.auth import hash_password
from app.db import Base, SessionLocal, engine
from app.models import User

DEMO_USERS = [("emp1", "emp123", "employee"), ("aud1", "aud123", "auditor"), ("admin", "admin123", "admin")]


def reset_db() -> None:
    from app import models  # noqa: F401

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def create_users(db) -> None:
    for username, password, role in DEMO_USERS:
        db.add(User(username=username, password_hash=hash_password(password), role=role))
    db.commit()


def main() -> None:
    reset_db()
    with SessionLocal() as db:
        create_users(db)
    print(f"Seeded {len(DEMO_USERS)} users: " + ", ".join(f"{u}/{p} ({r})" for u, p, r in DEMO_USERS))


if __name__ == "__main__":
    main()
