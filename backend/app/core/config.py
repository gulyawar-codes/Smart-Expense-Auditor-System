from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"

DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/expense_auditor"
    )
    ai_mode: str = "offline"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    cors_origins: str = ",".join(DEFAULT_CORS_ORIGINS)
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    tesseract_cmd: str = ""
    upload_dir: str = "uploads"
    max_upload_mb: int = 10

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [
            origin.strip() for origin in self.cors_origins.split(",") if origin.strip()
        ]
        return origins or list(DEFAULT_CORS_ORIGINS)


@lru_cache
def get_settings() -> Settings:
    return Settings()
