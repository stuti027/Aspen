from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str
    secret_key: str
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    github_client_id: str | None = None
    github_client_secret: str | None = None
    github_redirect_uri: str = "http://127.0.0.1:8000/api/auth/github/callback"
    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str = "http://127.0.0.1:8000/api/auth/google/callback"
    frontend_base_url: str = "http://localhost:5173"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()