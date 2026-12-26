"""Application settings loaded from environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime configuration for the backend service."""

    database_url: str = "postgresql+asyncpg://postgres:postgres@127.0.0.1:5433/ai_interviewer"
    redis_url: str = "redis://127.0.0.1:6379/0"

    jwt_secret_key: str = "dev-only-change-me-in-production-32chars"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440
    cookie_secure: bool = False

    google_api_key: str = ""
    gemini_chat_model: str = "gemini-3.5-flash"
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_embedding_dimensions: int = 768
    chat_rate_limit_per_minute: int = 20
    explain_rate_limit_per_minute: int = 30
    explain_cache_ttl_seconds: int = 604800  # 7 days

    cors_origins: str = "http://localhost:3000"

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """Split comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
