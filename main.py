"""
Multi-Source Review Sentiment Analyzer – FastAPI Backend
========================================================
Entry point: uvicorn backend.main:app --reload
"""

import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.config import APP_TITLE, APP_VERSION, API_PREFIX, ALLOWED_ORIGINS
from backend.models.database import init_db
from backend.routes import analyze, scrape, aggregate
import asyncio
import sys
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
# ── Logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s – %(message)s",
)
logger = logging.getLogger(__name__)

# ── App Init ───────────────────────────────────────────────────────────────────
app = FastAPI(
    title       = APP_TITLE,
    version     = APP_VERSION,
    description = "Analyze company reviews from multiple sources using VADER + BERT sentiment models.",
    docs_url    = "/docs",
    redoc_url   = "/redoc",
)

# ── CORS ───────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins     = ALLOWED_ORIGINS,
    allow_credentials = True,
    allow_methods     = ["*"],
    allow_headers     = ["*"],
)

# ── Database ───────────────────────────────────────────────────────────────────
@app.on_event("startup")
async def startup_event():
    logger.info("Initialising database…")
    init_db()
    logger.info("Database ready.")

# ── Routes ─────────────────────────────────────────────────────────────────────
app.include_router(analyze.router,   prefix=API_PREFIX)
app.include_router(scrape.router,    prefix=API_PREFIX)
app.include_router(aggregate.router, prefix=API_PREFIX)

# ── Health Check ───────────────────────────────────────────────────────────────
@app.get(f"{API_PREFIX}/health", tags=["Health"])
async def health_check():
    return {
        "status":  "ok",
        "app":     APP_TITLE,
        "version": APP_VERSION,
    }

@app.get("/", include_in_schema=False)
async def root():
    return JSONResponse({"message": f"Welcome to {APP_TITLE} API. Visit /docs for documentation."})
