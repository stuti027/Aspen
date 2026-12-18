from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"
NEON_ENV_FILE = PROJECT_ROOT / ".env.local"

DEV_SECRET_KEY = "aspen-local-development-secret-key-not-for-production"

# Load Neon variables first, then local backend settings.
# Existing process environment variables take precedence.
load_dotenv(dotenv_path=NEON_ENV_FILE)
load_dotenv(dotenv_path=ENV_FILE)


class Settings(BaseSettings):
    app_env: str = "development"

    database_url: str
    database_url_unpooled: str | None = None

    secret_key: str = DEV_SECRET_KEY

    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"

    github_client_id: str | None = None
    github_client_secret: str | None = None
    github_redirect_uri: str = "http://127.0.0.1:8000/api/auth/github/callback"

    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str = "http://127.0.0.1:8000/api/auth/google/callback"

    frontend_url: str = "http://localhost:5173"
    frontend_base_url: str = "http://localhost:5173"

    password_reset_expire_minutes: int = Field(default=30, gt=0)

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None
    smtp_use_tls: bool = True
    smtp_from_email: str | None = None

    @field_validator("database_url", "database_url_unpooled", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()

        if value.startswith("postgres://"):
            value = value.replace(
                "postgres://",
                "postgresql+psycopg://",
                1,
            )
        elif value.startswith("postgresql://"):
            value = value.replace(
                "postgresql://",
                "postgresql+psycopg://",
                1,
            )

        return value

    @field_validator("secret_key", mode="before")
    @classmethod
    def normalize_secret_key(cls, value: str | None) -> str:
        if value is None:
            return DEV_SECRET_KEY
        return value.strip().strip("\"'").strip() or DEV_SECRET_KEY

    @field_validator("gemini_api_key", mode="before")
    @classmethod
    def normalize_gemini_api_key(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip().strip("\"'").strip() or None

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
