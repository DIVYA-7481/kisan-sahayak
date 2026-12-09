"""FastAPI application factory."""
import logging
import threading
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import get_settings
from app.errors import error_detail, status_code_name
from app.frontend import mount_frontend
from app.routers import (
    chat, corpus, embeddings, evaluation, health, intent, lm,
    mandi, ner, retrieval, schemes, summarize,
)

log = logging.getLogger("kisan.api")
DEMO_QUERY = "टमाटर की पत्तियों पर काले धब्बे आ गए हैं, क्या करूँ?"


def warm_models() -> None:
    """Load the chat pipeline's models by answering the demo query once. Never raises."""
    from app.deps import is_mock
    from app.nlp import chat as real_chat
    from app.schemas.chat import ChatRequest

    if is_mock("chat"):
        log.info("Warm-up skipped: chat is in mock mode.")
        return
    started = time.perf_counter()
    try:
        reply = real_chat.reply(ChatRequest(message=DEMO_QUERY))
        log.info("Warm-up done in %.1f s (route=%s, confidence=%.2f).",
                 time.perf_counter() - started, reply.route, reply.confidence)
    except Exception:  # noqa: BLE001 - a failed warm-up must not stop the server
        log.exception("Warm-up failed; the first chat request will load the models instead.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if get_settings().warm_models:
        threading.Thread(target=warm_models, name="warm-models", daemon=True).start()
    yield


def _http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Give string details (route 404/405, legacy raises) the same {code, message} shape as module errors."""
    detail = exc.detail
    if not isinstance(detail, (dict, list)):
        detail = error_detail(status_code_name(exc.status_code), str(detail))
    return JSONResponse({"detail": detail}, status_code=exc.status_code, headers=getattr(exc, "headers", None))


def _unhandled_error(request: Request, exc: Exception) -> JSONResponse:
    # Handlers run outside the original except block, so pass the exception for the traceback.
    log.error("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(
        {"detail": error_detail("INTERNAL_ERROR", "Unexpected server error. See the server log for details.")},
        status_code=500,
    )


def create_app() -> FastAPI:
    s = get_settings()
    # Root keeps its WARNING default so libraries stay quiet; only the app's own loggers follow LOG_LEVEL.
    logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("kisan").setLevel(s.log_level.upper())
    app = FastAPI(
        title=s.app_name,
        version=s.app_version,
        description="Hindi agricultural advisory NLP API (disease, schemes, mandi prices).",
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def limit_body_size(request: Request, call_next):
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > s.max_request_bytes:
            return JSONResponse(
                {"detail": error_detail(
                    "REQUEST_TOO_LARGE",
                    f"Request body is {int(length):,} bytes; the limit is {s.max_request_bytes:,}.",
                    limit=s.max_request_bytes,
                )},
                status_code=413,
            )
        return await call_next(request)

    # Added after the size guard so it is the outer layer and the 413 still carries CORS headers.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origin_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(Exception, _unhandled_error)

    for module in (health, corpus, embeddings, lm, ner, intent,
                   retrieval, chat, mandi, schemes, summarize, evaluation):
        app.include_router(module.router, prefix=s.api_prefix)

    if not (s.serve_frontend and mount_frontend(app, s.frontend_dist)):
        @app.get("/", include_in_schema=False)
        def root() -> dict:
            return {"name": s.app_name, "version": s.app_version, "docs": "/docs", "api": s.api_prefix}

    return app


app = create_app()
