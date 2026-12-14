"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment settings for VeriLens."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_ENV: str = "development"
    APP_NAME: str = "VeriLens"
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    FRONTEND_ORIGIN: str = "http://localhost:5173"

    # LLM Provider settings
    LLM_PROVIDER: Literal["ollama", "groq", "mock"] = "ollama"
    ALLOW_LOCAL_FALLBACK: bool = True

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "gemma3:4b"
    OLLAMA_VERIFIER_MODEL: str = "mistral:latest"

    GROQ_API_KEY: str = ""
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GROQ_MODEL: str = "openai/gpt-oss-20b"
    GROQ_VERIFIER_MODEL: str = "openai/gpt-oss-120b"
    GROQ_EXTRA_MODELS: str = ""

    # Web search settings
    TAVILY_API_KEY: str = ""
    SEARCH_PROVIDER: Literal["tavily", "fixture", "disabled"] = "tavily"

    # Persistence & cache
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/verilens.db"
    SQLITE_PATH: str = "./data/verilens.db"
    UPLOAD_DIR: str = "./uploads"
    AVATAR_DIR: str = "./uploads/avatars"
    CACHE_TTL_SECONDS: int = Field(default=3600, ge=0)

    # Authentication & Security
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, ge=5, le=120)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, ge=1, le=60)
    REMEMBER_ME_DAYS: int = Field(default=30, ge=1, le=90)
    EMAIL_VERIFICATION_EXPIRE_HOURS: int = Field(default=24, ge=1, le=168)
    PASSWORD_RESET_EXPIRE_MINUTES: int = Field(default=30, ge=5, le=180)
    COOKIE_SECURE: bool = False
    LOGIN_RATE_LIMIT_PER_MINUTE: int = Field(default=10, ge=1, le=100)
    REQUIRE_EMAIL_VERIFICATION_FOR_LOGIN: bool = False

    # Optional SMTP Email Configuration (blank = honest dev-log mode)
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "noreply@verilens.local"
    SMTP_USE_TLS: bool = True

    # Configurable Free-Tier Usage Limits
    ENFORCE_USAGE_LIMITS: bool = False
    FREE_DAILY_ANALYSES_LIMIT: int = Field(default=25, ge=1)
    FREE_MONTHLY_ANALYSES_LIMIT: int = Field(default=300, ge=1)
    FREE_MAX_PDFS: int = Field(default=20, ge=1)
    FREE_MAX_STORAGE_MB: int = Field(default=100, ge=1)

    # Optional Admin Bootstrap (set in .env if desired)
    ADMIN_BOOTSTRAP_EMAIL: str = ""
    ADMIN_BOOTSTRAP_PASSWORD: str = ""
    ADMIN_BOOTSTRAP_NAME: str = "VeriLens Admin"

    # Guardrails, concurrency & timeouts
    MIN_PROMPT_CHARS: int = 3
    MAX_PROMPT_CHARS: int = 2000
    MAX_PDF_SIZE_MB: int = 15
    MAX_PDF_PAGES: int = 200
    MAX_CONCURRENT_CLAIMS: int = Field(default=3, ge=1, le=10)
    LLM_TIMEOUT_SECONDS: int = Field(default=90, ge=5, le=300)
    GENERATOR_TIMEOUT_SECONDS: int = Field(default=90, ge=5, le=300)
    JUDGE_TIMEOUT_SECONDS: int = Field(default=90, ge=5, le=300)
    SEARCH_TIMEOUT_SECONDS: int = Field(default=12, ge=3, le=60)
    CIRCUIT_BREAKER_THRESHOLD: int = Field(default=3, ge=1, le=20)
    CIRCUIT_BREAKER_COOLDOWN_SECONDS: int = Field(default=60, ge=5, le=600)
    RATE_LIMIT_PER_MINUTE: int = Field(default=30, ge=1)
    PROMPT_VERSION: str = "v1.0.0"

    @property
    def cors_origins(self) -> list[str]:
        origins = [o.strip() for o in self.FRONTEND_ORIGIN.split(",") if o.strip()]
        for local_default in ("http://localhost:5173", "http://127.0.0.1:5173"):
            if local_default not in origins:
                origins.append(local_default)
        return origins

    @property
    def max_pdf_size_bytes(self) -> int:
        return self.MAX_PDF_SIZE_MB * 1024 * 1024

    @property
    def effective_jwt_secret(self) -> str:
        if self.JWT_SECRET_KEY.strip():
            return self.JWT_SECRET_KEY.strip()
        if self.APP_ENV == "production":
            raise RuntimeError("JWT_SECRET_KEY must be configured in production.")
        secret_file = Path(self.SQLITE_PATH).parent / ".jwt_dev_secret"
        secret_file.parent.mkdir(parents=True, exist_ok=True)
        if secret_file.exists():
            return secret_file.read_text(encoding="utf-8").strip()
        import secrets

        generated = secrets.token_urlsafe(48)
        secret_file.write_text(generated, encoding="utf-8")
        return generated

    def ensure_directories(self) -> None:
        Path(self.SQLITE_PATH).parent.mkdir(parents=True, exist_ok=True)
        Path(self.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
        Path(self.AVATAR_DIR).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    settings = Settings()
    settings.ensure_directories()
    return settings
