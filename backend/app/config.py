"""Application configuration loaded from environment variables and optional .env files."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Runtime settings for the Incident Log Analyzer backend."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Incident Log Analyzer API"
    app_version: str = "1.0.0"

    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-2.5-flash", alias="GEMINI_MODEL")
    analysis_mode: str = Field(default="auto", alias="ANALYSIS_MODE")
    llm_timeout_seconds: float = Field(default=30.0, alias="LLM_TIMEOUT_SECONDS")

    max_file_size_mb: int = Field(default=5, alias="MAX_FILE_SIZE_MB")
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="CORS_ORIGINS",
    )
    database_path: str = Field(
        default=str(BACKEND_DIR / "data" / "incidents.db"),
        alias="DATABASE_PATH",
    )

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [item.strip() for item in self.cors_origins.split(",") if item.strip()]
        return origins or ["http://localhost:5173"]

    @property
    def has_api_key(self) -> bool:
        key = self.gemini_api_key.strip()
        return bool(key and key.lower() not in {"your_api_key_here", "changeme", "none"})

    @property
    def effective_default_mode(self) -> str:
        mode = self.analysis_mode.strip().lower()
        if mode in {"demo", "rule_based"}:
            return "demo"
        if mode == "ai" and self.has_api_key:
            return "ai"
        return "ai" if self.has_api_key else "demo"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
