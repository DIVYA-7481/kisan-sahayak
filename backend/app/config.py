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
    # Requests whose Content-Length exceeds this get 413 before the body is read. /corpus/analyze accepts
    # up to 2M characters, which is ~6 MB of UTF-8 Devanagari, so the default leaves headroom for JSON.
    max_request_bytes: int = 8 * 1024 * 1024
    # Run one chat request in a background thread at startup so the intent/NER/retrieval models are loaded
    # before the first real user (the cold first call takes 20-30 s with the transformer models).
    warm_models: bool = False
    log_level: str = "INFO"
    # Single-service deployment (e.g. one Render web service): serve the built dashboard from frontend/dist
    # on the same origin as the API. Off by default; local dev uses the Vite server on :5173.
    serve_frontend: bool = False
    frontend_dist: Path = ROOT_DIR / "frontend" / "dist"
    data_dir: Path = ROOT_DIR / "data"
    model_dir: Path = ROOT_DIR / "models"

    # Mandi prices. Without a key the mandi module serves cached or sample CSV data instead.
    data_gov_api_key: Optional[str] = None
    # "Variety-wise Daily Market Prices Data of Commodity" (Agmarknet): full history, filterable by date.
    # The older "current daily price" resource (9ef84268-d588-465a-a308-a864a43d0070) only holds today's partial feed.
    mandi_resource_id: str = "35985678-0d79-46b4-9ed6-6f13308a1d24"
    mandi_timeout_s: float = 8.0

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
