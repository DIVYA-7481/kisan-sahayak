"""Serve the built React dashboard from the API process (single-service deployment).

Mounted at "/" after every API route, so API routes, /docs and /openapi.json always win. Unknown GET paths
such as /chat or /services?tab=mandi fall back to index.html for client-side routing; anything under /api
keeps the API's JSON 404 instead of receiving the HTML page.
"""
import logging
from pathlib import Path

from fastapi import FastAPI
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

log = logging.getLogger("kisan.api")


class SpaStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        route = path.replace("\\", "/")
        if route == "api" or route.startswith("api/"):
            raise HTTPException(status_code=404)
        try:
            response = await super().get_response(path, scope)
        except HTTPException as exc:
            if exc.status_code != 404 or scope["method"] not in ("GET", "HEAD"):
                raise
            response = await super().get_response("index.html", scope)
        if route.startswith("assets/"):
            # Vite fingerprints asset names, so they can be cached for a long time.
            response.headers["Cache-Control"] = "public, max-age=2592000, immutable"
        else:
            # index.html must be revalidated so a redeploy is picked up immediately.
            response.headers["Cache-Control"] = "no-cache"
        return response


def mount_frontend(app: FastAPI, dist: Path) -> bool:
    if not (dist / "index.html").is_file():
        log.warning("SERVE_FRONTEND is on but %s has no index.html; run `npm run build` in frontend/.", dist)
        return False
    app.mount("/", SpaStaticFiles(directory=dist, html=True), name="frontend")
    log.info("Serving the dashboard from %s", dist)
    return True
