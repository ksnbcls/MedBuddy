"""Application settings for the MedBuddy backend.

Values are read from backend/.env first and may be overridden by process
environment variables. No secrets are hard-coded in this module.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    """Runtime configuration shared by the FastAPI application and database layer."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "MedBuddy API"
    app_version: str = "0.1.0"
    api_prefix: str = "/api"

    db_host: str
    db_port: int = Field(default=3306, ge=1, le=65535)
    db_name: str
    db_user: str
    db_password: SecretStr

    db_connect_timeout: int = Field(default=5, ge=1, le=60)
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    db_pool_recycle: int = Field(default=1800, ge=1)
    db_pool_timeout: int = Field(default=30, ge=1)

    auth_token_secret: SecretStr | None = None
    auth_token_ttl_seconds: int = Field(default=3600, ge=60, le=604800)
    auth_token_issuer: str = "medbuddy"

    llm_api_key: SecretStr | None = None
    llm_base_url: str = "https://api.deepseek.com"
    llm_model: str = "deepseek-chat"
    llm_timeout_seconds: float = Field(default=60.0, gt=0, le=600)

    file_storage_dir: Path = Field(default=BACKEND_DIR / "storage")
    attachment_upload_session_ttl_seconds: int = Field(
        default=300,
        ge=60,
        le=1800,
    )

    @property
    def database_url(self) -> URL:
        """Build the SQLAlchemy URL with URL.create instead of string concatenation."""

        return URL.create(
            drivername="mysql+pymysql",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
            query={"charset": "utf8mb4"},
        )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""

    return Settings()
