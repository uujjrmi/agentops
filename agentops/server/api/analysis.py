"""Analysis API — clustering, regression, eval generation."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentops.analysis.clustering import FailureClusterer
from agentops.analysis.regression import detect_regression, generate_eval_cases
from agentops.server.api.metrics import _load_traces
from agentops.server.db import FailureClusterORM, TraceORM, get_db
from agentops.sdk.models import FailureType

router = APIRouter(prefix="/api/v1/analysis", tags=["analysis"])
_clusterer = FailureClusterer()


@router.post("/cluster")
async def run_clustering(
    agent: str = Query(...),
    window_days: int = Query(30),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    traces = await _load_traces(db, agent, window_days)
    clusters = _clusterer.cluster(traces, agent)

    # Persist clusters
    for c in clusters:
        orm = FailureClusterORM(
            cluster_id=c.cluster_id,
            agent_name=c.agent_name,
            label=c.label,
            summary=c.summary,
            failure_type=c.failure_type.value if c.failure_type else None,
            size=c.size,
            trace_ids=c.trace_ids,
            centroid_trace_id=c.centroid_trace_id,
        )
        db.add(orm)
    await db.commit()

    return [c.model_dump(mode="json") for c in clusters]


@router.get("/clusters")
async def list_clusters(
    agent: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    q = select(FailureClusterORM).order_by(FailureClusterORM.created_at.desc())
    if agent:
        q = q.where(FailureClusterORM.agent_name == agent)
    result = await db.execute(q)
    rows = result.scalars().all()
    return [
        {
            "cluster_id": r.cluster_id,
            "agent_name": r.agent_name,
            "label": r.label,
            "summary": r.summary,
            "failure_type": r.failure_type,
            "size": r.size,
            "centroid_trace_id": r.centroid_trace_id,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.post("/regression")
async def regression_check(
    agent: str = Query(...),
    baseline_version: str = Query(...),
    candidate_version: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    q_base = (
        select(TraceORM)
        .where(TraceORM.agent_name == agent)
        .where(TraceORM.agent_version == baseline_version)
    )
    q_cand = (
        select(TraceORM)
        .where(TraceORM.agent_name == agent)
        .where(TraceORM.agent_version == candidate_version)
    )
    base_rows = (await db.execute(q_base)).scalars().all()
    cand_rows = (await db.execute(q_cand)).scalars().all()

    # Reuse metrics load helper for conversion
    base_traces = await _load_traces(db, agent, window_days=9999)
    base_traces = [t for t in base_traces if t.agent_version == baseline_version]
    cand_traces = [t for t in base_traces if t.agent_version == candidate_version]

    report = detect_regression(
        base_traces,
        cand_traces,
        agent_name=agent,
        baseline_version=baseline_version,
        candidate_version=candidate_version,
    )
    return {
        "agent": agent,
        "has_regression": report.has_regression,
        "regressions": report.regressions,
        "improvements": report.improvements,
        "new_failure_types": report.new_failure_types,
        "summary": report.summary(),
    }


@router.get("/eval-cases")
async def eval_cases(
    agent: str = Query(...),
    window_days: int = Query(30),
    max_cases: int = Query(100, le=500),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    traces = await _load_traces(db, agent, window_days)
    cases = generate_eval_cases(traces, max_cases=max_cases)
    return cases
