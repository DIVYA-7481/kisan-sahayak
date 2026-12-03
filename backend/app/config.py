"""Central settings. Values come from environment variables or the repo-root .env file."""
from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]  # backend/app/config.py -> repo root

MODULES = (
    "corpus", "embeddings", "lm", "ner", "intent",
    "retrieval", "chat", "mandi", "schemes", "summarize", "evaluation",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    app_name: str = "Kisan Sahayak API"
    app_version: str = "0.1.0"
    api_prefix: str = "/api/v1"

    use_mock: bool = True
    use_mock_corpus: Optional[bool] = None
    use_mock_embeddings: Optional[bool] = None
    use_mock_lm: Optional[bool] = None
    use_mock_ner: Optional[bool] = None
    use_mock_intent: Optional[bool] = None
    use_mock_retrieval: Optional[bool] = None
    use_mock_chat: Optional[bool] = None
    use_mock_mandi: Optional[bool] = None
    use_mock_schemes: Optional[bool] = None
    use_mock_summarize: Optional[bool] = None
    use_mock_evaluation: Optional[bool] = None

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    data_dir: Path = ROOT_DIR / "data"
    model_dir: Path = ROOT_DIR / "models"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def is_mock(self, module: str) -> bool:
        """Per-module override wins; otherwise fall back to the global USE_MOCK."""
        override = getattr(self, f"use_mock_{module}", None)
        return self.use_mock if override is None else override


@lru_cache
def get_settings() -> Settings:
    return Settings()
