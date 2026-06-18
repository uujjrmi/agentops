"""Reliability metrics API."""

from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from agentops.analysis.scoring import compute_reliability_score
from agentops.sdk.models import StepStatus, TraceEvent, TraceStep, ToolEvent
from agentops.server.db import TraceORM, get_db

router = APIRouter(prefix="/api/v1/metrics", tags=["metrics"])


@router.get("/reliability")
async def reliability(
    agent: str = Query(..., description="Agent name"),
    window_days: int = Query(7),
    db: AsyncSession = Depends(get_db),
) -> dict:
    traces = await _load_traces(db, agent, window_days)
    score = compute_reliability_score(traces, agent, window_days)
    return score.model_dump(mode="json")


@router.get("/summary")
async def summary(
    agent: str | None = Query(None),
    window_days: int = Query(7),
    db: AsyncSession = Depends(get_db),
) -> dict:
    cutoff = datetime.utcnow() - timedelta(days=window_days)
    q = select(TraceORM).where(TraceORM.started_at >= cutoff)
    if agent:
        q = q.where(TraceORM.agent_name == agent)
    result = await db.execute(q)
    rows = result.scalars().all()

    total = len(rows)
    successes = sum(1 for r in rows if r.status == "success")
    failures = total - successes
    avg_latency = sum(r.total_latency_ms for r in rows) / total if total else 0
    total_tokens = sum(r.total_tokens for r in rows)
    total_cost = sum(r.total_cost_usd for r in rows)
    failure_breakdown: dict[str, int] = {}
    for r in rows:
        if r.failure_type:
            failure_breakdown[r.failure_type] = failure_breakdown.get(r.failure_type, 0) + 1

    return {
        "agent": agent,
        "window_days": window_days,
        "total_traces": total,
        "successes": successes,
        "failures": failures,
        "success_rate": successes / total if total else 0,
        "avg_latency_ms": round(avg_latency, 2),
        "total_tokens": total_tokens,
        "total_cost_usd": round(total_cost, 6),
        "failure_breakdown": failure_breakdown,
    }


@router.get("/timeseries")
async def timeseries(
    agent: str | None = Query(None),
    window_days: int = Query(30),
    granularity: str = Query("day", enum=["hour", "day"]),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    cutoff = datetime.utcnow() - timedelta(days=window_days)
    q = select(TraceORM).where(TraceORM.started_at >= cutoff).order_by(TraceORM.started_at)
    if agent:
        q = q.where(TraceORM.agent_name == agent)
    result = await db.execute(q)
    rows = result.scalars().all()

    buckets: dict[str, dict] = {}
    for r in rows:
        if granularity == "hour":
            key = r.started_at.strftime("%Y-%m-%dT%H:00:00")
        else:
            key = r.started_at.strftime("%Y-%m-%d")
        if key not in buckets:
            buckets[key] = {"timestamp": key, "total": 0, "successes": 0, "failures": 0}
        buckets[key]["total"] += 1
        if r.status == "success":
            buckets[key]["successes"] += 1
        else:
            buckets[key]["failures"] += 1

    for b in buckets.values():
        b["success_rate"] = b["successes"] / b["total"] if b["total"] else 0

    return sorted(buckets.values(), key=lambda x: x["timestamp"])


async def _load_traces(
    db: AsyncSession, agent: str, window_days: int
) -> list[TraceEvent]:
    cutoff = datetime.utcnow() - timedelta(days=window_days)
    q = (
        select(TraceORM)
        .where(TraceORM.agent_name == agent)
        .where(TraceORM.started_at >= cutoff)
    )
    result = await db.execute(q)
    rows = result.scalars().all()
    traces = []
    for r in rows:
        steps = []
        for s in (r.steps_json or []):
            te = None
            if s.get("tool_event"):
                te = ToolEvent(**s["tool_event"])
            steps.append(
                TraceStep(
                    step_id=s.get("step_id", ""),
                    step_type=s.get("step_type", ""),
                    input=s.get("input"),
                    output=s.get("output"),
                    tool_event=te,
                    status=s.get("status", "success"),
                    latency_ms=s.get("latency_ms", 0),
                    prompt_tokens=s.get("prompt_tokens", 0),
                    completion_tokens=s.get("completion_tokens", 0),
                    cost_usd=s.get("cost_usd", 0),
                )
            )
        from agentops.sdk.models import FailureType
        traces.append(
            TraceEvent(
                trace_id=r.trace_id,
                session_id=r.session_id or "",
                agent_name=r.agent_name,
                agent_version=r.agent_version or "unknown",
                task=r.task,
                steps=steps,
                status=r.status,
                failure_type=FailureType(r.failure_type) if r.failure_type else None,
                failure_message=r.failure_message,
                total_latency_ms=r.total_latency_ms or 0,
                total_tokens=r.total_tokens or 0,
                total_cost_usd=r.total_cost_usd or 0,
                started_at=r.started_at,
            )
        )
    return traces
