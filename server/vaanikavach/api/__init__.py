"""VaaniKavach API (FastAPI): REST + WebSocket.

Run:  uvicorn vaanikavach.api:app --host 0.0.0.0 --port 8000

Privacy stance: uploaded audio is processed in memory and discarded; protected contacts are
stored as encrypted voiceprint vectors only; the event log keeps scores, keyword categories
and verdicts, never audio or transcripts.
"""
from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .. import __version__, db, ratelimit, security
from ..bus import make_bus
from ..settings import get_settings
from . import admin, analysis, common, demo, devices
from .engine import get_engine

log = logging.getLogger("vaanikavach")
PKG = Path(__file__).resolve().parents[1]

CSP = ("default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
       "script-src 'self'; connect-src 'self' ws: wss:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


WEB_TYPES = {".webmanifest": "application/manifest+json", ".js": "text/javascript", ".svg": "image/svg+xml"}


def web_dir() -> Path | None:
    """Folder with the built web app, if there is one (VK_WEB_DIR, or ../web/dist next to the server)."""
    for cand in (os.environ.get("VK_WEB_DIR"), PKG.parents[1] / "web" / "dist"):
        if cand and (Path(cand) / "index.html").is_file():
            return Path(cand)
    return None


def create_app() -> FastAPI:
    cfg = get_settings()
    problems = cfg.validate()
    if problems:
        raise RuntimeError("refusing to start: " + "; ".join(problems))

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db.init_engine()
        with db.session() as s:
            security.bootstrap_admin(s)
            log.info("purged at start-up: %s", db.purge_old(s, cfg.event_retention_days, cfg.handshake_ttl_s))
        app.state.bus = make_bus(cfg.redis_url)
        if cfg.preload_models:
            log.info("loading models…")
            log.info("models ready: %s", await asyncio.to_thread(get_engine().warm_up, cfg.enable_asr))

        async def janitor() -> None:                      # storage limitation, once an hour
            while True:
                await asyncio.sleep(3600)
                with db.session() as s:
                    db.purge_old(s, cfg.event_retention_days, cfg.handshake_ttl_s)

        task = asyncio.create_task(janitor())
        yield
        task.cancel()
        await app.state.bus.close()

    app = FastAPI(title="VaaniKavach API", version=__version__, lifespan=lifespan,
                  description="Voice-integrity scoring for calls and voice notes, with device-to-device caller verification.")
    if cfg.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=list(cfg.cors_origins), allow_methods=["*"],
                           allow_headers=["authorization", "x-api-key", "content-type"])

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Permissions-Policy", "microphone=(self), camera=(), geolocation=()")
        if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
            response.headers.setdefault("Content-Security-Policy", CSP)
        if request.url.path.startswith("/v1/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    for r in (admin.router, analysis.router, devices.router, demo.router):
        app.include_router(r)
    app.mount("/samples", StaticFiles(directory=PKG / "assets" / "samples"), name="samples")

    dist = web_dir()
    if dist is not None:
        @app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
        def spa(path: str):
            """Serve the web app; unknown paths fall back to index.html (client-side routing)."""
            if path.startswith(("v1/", "metrics", "docs", "openapi.json", "samples/")):
                raise HTTPException(404, "not found")
            f = (dist / path).resolve()
            if path and f.is_file() and dist.resolve() in f.parents:
                # hashed build files are immutable; everything else (service worker, manifest, icons) is revalidated
                cache = "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
                return FileResponse(f, media_type=WEB_TYPES.get(f.suffix), headers={"Cache-Control": cache})
            return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})
    else:
        @app.get("/", include_in_schema=False)
        def no_web() -> dict:
            return {"service": "VaaniKavach API", "version": __version__, "docs": "/docs",
                    "note": "the web app is not built: run `npm run build` in web/ or set VK_WEB_DIR"}

    return app


def reset_for_tests() -> None:
    get_settings.cache_clear()
    ratelimit.reset()
    common.reset_slots()


app = create_app()
