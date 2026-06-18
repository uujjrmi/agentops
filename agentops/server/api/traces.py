"""Trace ingestion and retrieval API."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentops.analysis.failure_detector import FailureDetector
from agentops.sdk.models import AgentSession, TraceEvent
from agentops.server.db import AgentSessionORM, TraceORM, get_db

router = APIRouter(prefix="/api/v1", tags=["traces"])
_detector = FailureDetector()


@router.post("/sessions", status_code=201)
async def create_session(
    session: AgentSession,
    db: AsyncSession = Depends(get_db),
) -> dict:
    orm = AgentSessionORM(
        session_id=session.session_id,
        agent_name=session.agent_name,
        agent_version=session.agent_version,
        user_id=session.user_id,
        metadata_=session.metadata,
    )
    db.add(orm)
    await db.commit()
    return {"session_id": session.session_id}


@router.post("/traces", status_code=201)
async def ingest_trace(
    trace: TraceEvent,
    db: AsyncSession = Depends(get_db),
) -> dict:
    # Auto-detect failure type if not provided
    if trace.status.value == "failure" and trace.failure_type is None:
        ft, msg = _detector.detect(trace)
        trace.failure_type = ft
        if msg and not trace.failure_message:
            trace.failure_message = msg

    orm = TraceORM(
        trace_id=trace.trace_id,
        session_id=trace.session_id,
        agent_name=trace.agent_name,
        agent_version=trace.agent_version,
        task=trace.task,
        status=trace.status.value,
        failure_type=trace.failure_type.value if trace.failure_type else None,
        failure_message=trace.failure_message,
        total_latency_ms=trace.total_latency_ms,
        total_tokens=trace.total_tokens,
        total_cost_usd=trace.total_cost_usd,
        metadata_=trace.metadata,
        started_at=trace.started_at,
        ended_at=trace.ended_at,
        steps_json=[s.model_dump(mode="json") for s in trace.steps],
    )
    db.add(orm)
    await db.commit()
    return {"trace_id": trace.trace_id}


@router.get("/traces")
async def list_traces(
    agent: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, le=1000),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    q = select(TraceORM).order_by(TraceORM.started_at.desc()).limit(limit).offset(offset)
    if agent:
        q = q.where(TraceORM.agent_name == agent)
    if status:
        q = q.where(TraceORM.status == status)
    result = await db.execute(q)
    rows = result.scalars().all()
    return [_trace_to_dict(r) for r in rows]


@router.get("/traces/{trace_id}")
async def get_trace(trace_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    result = await db.execute(select(TraceORM).where(TraceORM.trace_id == trace_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Trace not found")
    return _trace_to_dict(row, include_steps=True)


def _trace_to_dict(row: TraceORM, include_steps: bool = False) -> dict:
    d = {
        "trace_id": row.trace_id,
        "session_id": row.session_id,
        "agent_name": row.agent_name,
        "agent_version": row.agent_version,
        "task": row.task,
        "status": row.status,
        "failure_type": row.failure_type,
        "failure_message": row.failure_message,
        "total_latency_ms": row.total_latency_ms,
        "total_tokens": row.total_tokens,
        "total_cost_usd": row.total_cost_usd,
        "started_at": row.started_at.isoformat() if row.started_at else None,
    }
    if include_steps:
        d["steps"] = row.steps_json
    return d
