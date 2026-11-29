"""FastAPI application: API + job queue + retention sweeper + static frontend (single origin)."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .api import api_router
from .config import get_settings
from .db import SessionLocal, init_db
from .jobs import get_queue

log = logging.getLogger("ecr")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


async def _retention_loop(interval_seconds: int = 3600) -> None:
    from .services import sweep_expired_audio

    while True:
        try:
            db = SessionLocal()
            try:
                removed = sweep_expired_audio(db)
                if removed:
                    log.info("retention: removed %s expired recordings", removed)
            finally:
                db.close()
        except Exception:  # pragma: no cover
            log.exception("retention sweep failed")
        await asyncio.sleep(interval_seconds)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    init_db()
    queue = get_queue()
    await queue.start()
    retention_task = asyncio.create_task(_retention_loop())
    if settings.warmup_on_startup:
        from .speech.registry import get_registry

        def _warmup_done(fut: asyncio.Future) -> None:
            # warmup() logs its own per-provider result; this catches anything it didn't.
            if not fut.cancelled() and fut.exception() is not None:
                log.error("startup speech warmup crashed", exc_info=fut.exception())

        loop = asyncio.get_running_loop()
        loop.run_in_executor(None, get_registry().warmup).add_done_callback(_warmup_done)
    log.info("Every Child Reads %s ready (profile=%s)", __version__, settings.speech_profile)
    try:
        yield
    finally:
        retention_task.cancel()
        await queue.stop()


app = FastAPI(title="Every Child Reads", version=__version__, lifespan=lifespan)
app.include_router(api_router)


@app.exception_handler(ValueError)
async def _value_error(_: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


# ---- static frontend (built with `npm run build`) ------------------------------------------
_dist: Path = get_settings().frontend_dist
if _dist.exists():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str):
        candidate = (_dist / full_path).resolve()
        if full_path and candidate.is_file() and _dist.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(_dist / "index.html")

else:  # pragma: no cover - dev without a build

    @app.get("/", include_in_schema=False)
    async def root() -> dict:
        return {"app": "Every Child Reads", "docs": "/docs", "note": "frontend not built; run `npm run build`"}
