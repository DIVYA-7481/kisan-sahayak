"""FastAPI application factory."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import (
    chat, corpus, embeddings, evaluation, health, intent, lm,
    mandi, ner, retrieval, schemes, summarize,
)


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(
        title=s.app_name,
        version=s.app_version,
        description="Hindi agricultural advisory NLP API (disease, schemes, mandi prices).",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origin_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    for module in (health, corpus, embeddings, lm, ner, intent,
                   retrieval, chat, mandi, schemes, summarize, evaluation):
        app.include_router(module.router, prefix=s.api_prefix)

    @app.get("/", include_in_schema=False)
    def root() -> dict:
        return {"name": s.app_name, "version": s.app_version, "docs": "/docs", "api": s.api_prefix}

    return app


app = create_app()
