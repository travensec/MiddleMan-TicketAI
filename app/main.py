"""MiddleMan - TicketAI: FastAPI application.

Run locally:  python -m uvicorn app.main:app --reload
API docs:     http://localhost:8000/docs
"""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

import anyio
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import config
from app.api import general, requester, technician
from app.db import init_db
from app.errors import ServiceError
from app.seed import seed_demo_data
from app.services import lifecycle

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
for noisy in ("httpx", "httpx2", "openai"):  # the OpenAI SDK logs through httpx2
    logging.getLogger(noisy).setLevel(logging.WARNING)
log = logging.getLogger("middleman")

STATIC_DIR = Path(__file__).resolve().parent / "static"
CONTENT_SECURITY_POLICY = ("default-src 'self'; img-src 'self' data:; object-src 'none'; "
                           "base-uri 'none'; frame-ancestors 'none'")


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Sync routes run in a thread pool. Leave headroom beyond the capped AI turns
    # so dashboard reads stay fast while several chats wait on OpenAI.
    anyio.to_thread.current_default_thread_limiter().total_tokens = max(40, config.MAX_CONCURRENT_AI_TURNS * 4)
    init_db()  # creates or upgrades the schema; never deletes data
    lifecycle.remove_expired_tickets(force=True)
    if config.SEED_DEMO_DATA and seed_demo_data():  # only the seed browser ID sees these (the demo recorder)
        log.info("Inserted demo example tickets.")
    log.info("AI mode: %s%s", config.AI_MODE, f" ({config.OPENAI_MODEL})" if config.AI_MODE == "live" else "")
    yield


app = FastAPI(title="MiddleMan - TicketAI",
              description="Multi-agent AI IT support and ticket management platform (demo).",
              version="2.0.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
for router in (general.router, requester.router, technician.router):
    app.include_router(router)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
        response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY  # only our own scripts run
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.exception_handler(ServiceError)
async def service_error(_: Request, exc: ServiceError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.exception_handler(Exception)
async def unexpected_error(_: Request, exc: Exception):
    log.exception("Unhandled error")
    return JSONResponse(status_code=500, content={"detail": "Something went wrong on the server."})


@app.get("/", include_in_schema=False)
def requester_portal():
    return FileResponse(STATIC_DIR / "requester.html")


@app.get("/tickets", include_in_schema=False)
def technician_portal():
    return FileResponse(STATIC_DIR / "technician.html")
