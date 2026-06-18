"""Reliability scoring — computes per-agent metrics from trace data."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Sequence

from agentops.sdk.models import FailureType, ReliabilityScore, StepStatus, TraceEvent


def compute_reliability_score(
    traces: Sequence[TraceEvent],
    agent_name: str,
    window_days: int = 7,
) -> ReliabilityScore:
    cutoff = datetime.utcnow() - timedelta(days=window_days)
    window_traces = [t for t in traces if t.started_at >= cutoff]

    if not window_traces:
        return ReliabilityScore(
            agent_name=agent_name,
            window_days=window_days,
            task_success_rate=0.0,
            recovery_rate=0.0,
            retry_rate=0.0,
            total_traces=0,
        )

    total = len(window_traces)
    successes = sum(1 for t in window_traces if t.status == StepStatus.SUCCESS)
    task_success_rate = successes / total

    # Recovery rate: traces that failed but had at least one retry step and succeeded
    retried = [t for t in window_traces if any(s.status == StepStatus.RETRY for s in t.steps)]
    recovered = [
        t for t in retried if t.status == StepStatus.SUCCESS
    ]
    recovery_rate = len(recovered) / len(retried) if retried else 0.0

    # Retry rate: fraction of traces with any retry step
    retry_rate = len(retried) / total

    # Failure breakdown by type
    failure_breakdown: dict[str, int] = defaultdict(int)
    for t in window_traces:
        if t.failure_type:
            failure_breakdown[t.failure_type.value] += 1

    # Per-tool reliability
    tool_totals: dict[str, int] = defaultdict(int)
    tool_successes: dict[str, int] = defaultdict(int)
    for t in window_traces:
        for step in t.steps:
            if step.tool_event:
                name = step.tool_event.tool_name
                tool_totals[name] += 1
                if step.status == StepStatus.SUCCESS:
                    tool_successes[name] += 1
    tool_reliability = {
        name: tool_successes[name] / tool_totals[name]
        for name in tool_totals
    }

    return ReliabilityScore(
        agent_name=agent_name,
        window_days=window_days,
        task_success_rate=round(task_success_rate, 4),
        recovery_rate=round(recovery_rate, 4),
        retry_rate=round(retry_rate, 4),
        tool_reliability={k: round(v, 4) for k, v in tool_reliability.items()},
        failure_breakdown=dict(failure_breakdown),
        total_traces=total,
    )
