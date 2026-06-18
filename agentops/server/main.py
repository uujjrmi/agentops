"""AgentOps FastAPI application."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from agentops.server.api import analysis_router, metrics_router, traces_router
from agentops.server.config import settings
from agentops.server.db.session import create_tables

logging.basicConfig(level=settings.log_level)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AgentOps",
    description="Observability and reliability platform for AI agents",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(traces_router)
app.include_router(metrics_router)
app.include_router(analysis_router)


@app.on_event("startup")
async def startup() -> None:
    logger.info("Starting AgentOps server…")
    await create_tables()
    logger.info("Database tables ready.")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "version": "0.1.0"}


@app.get("/")
async def root() -> dict:
    return {
        "name": "AgentOps",
        "docs": "/docs",
        "health": "/health",
    }
