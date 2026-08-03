from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Northstar Market Intelligence"
    app_environment: str = "development"
    database_path: Path = Path("data/northstar.db")
    market_cache_ttl_seconds: int = Field(default=300, ge=30, le=86_400)
    allow_demo_fallback: bool = True

    openai_api_key: str | None = None
    openai_model: str = "gpt-5.6"
    openai_embedding_model: str = "text-embedding-3-small"
    finnhub_api_key: str | None = None

    default_weekly_contribution: float = Field(default=100.0, ge=0)
    default_target_alpha_pct: float = Field(default=2.0, ge=-100, le=100)

    @property
    def database_absolute_path(self) -> Path:
        path = self.database_path
        if not path.is_absolute():
            path = Path.cwd() / path
        path.parent.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
