"""Application settings, read from environment variables / backend/.env. Owner: Monika (Member 1 – Backend & System Integration)."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite:///./policy.db"
    # Set automatically by Vercel's Neon integration: the direct (non-pooled) connection. Preferred when
    # present — PgBouncer transaction pooling breaks session advisory locks (seed_if_empty) and is not
    # needed at demo scale.
    database_url_unpooled: str = ""
    jwt_secret: str = "change-me-in-env"
    jwt_expire_hours: int = 8

    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    groq_fallback_model: str = "openai/gpt-oss-20b"
    llm_timeout_s: float = 8.0
    # Per-user calls per minute to LLM-backed endpoints (/ask, /compare); 0 = no limit (tests, eval).
    ask_rate_per_min: int = 20
    # If set, the "admin" demo account's password is reset to this on start-up (deployments).
    admin_password: str = ""

    frontend_origin: str = "http://localhost:5173"
    upload_dir: str = "./uploads"
    max_upload_mb: int = 10

    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    models_cache: str = "./models_cache"
    # Set to true to skip loading MiniLM (BM25-only retrieval) — handy for fast tests.
    disable_embeddings: bool = False
    # Deployment (Vercel): create tables + demo users + corpus on first start if the DB is empty.
    auto_seed: bool = False

    @property
    def llm_enabled(self) -> bool:
        return bool(self.groq_api_key.strip())


settings = Settings()
