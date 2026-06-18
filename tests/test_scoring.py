"""Tests for reliability scoring."""

from datetime import datetime, timedelta

import pytest

from agentops.analysis.scoring import compute_reliability_score
from agentops.sdk.models import FailureType, StepStatus, ToolEvent, TraceEvent, TraceStep


def make_trace(status: StepStatus = StepStatus.SUCCESS, **kwargs) -> TraceEvent:
    return TraceEvent(
        session_id="s1",
        agent_name="test-agent",
        status=status,
        started_at=datetime.utcnow(),
        **kwargs,
    )


def test_perfect_score():
    traces = [make_trace(StepStatus.SUCCESS) for _ in range(10)]
    score = compute_reliability_score(traces, "test-agent", window_days=7)
    assert score.task_success_rate == 1.0
    assert score.total_traces == 10


def test_zero_score():
    traces = [make_trace(StepStatus.FAILURE) for _ in range(5)]
    score = compute_reliability_score(traces, "test-agent", window_days=7)
    assert score.task_success_rate == 0.0
    assert score.total_traces == 5


def test_mixed_score():
    traces = (
        [make_trace(StepStatus.SUCCESS) for _ in range(7)]
        + [make_trace(StepStatus.FAILURE) for _ in range(3)]
    )
    score = compute_reliability_score(traces, "test-agent", window_days=7)
    assert abs(score.task_success_rate - 0.7) < 0.01


def test_empty_window():
    old_trace = make_trace(StepStatus.SUCCESS)
    old_trace.started_at = datetime.utcnow() - timedelta(days=30)
    score = compute_reliability_score([old_trace], "test-agent", window_days=7)
    assert score.total_traces == 0


def test_tool_reliability():
    def tool_step(name: str, ok: bool) -> TraceStep:
        return TraceStep(
            step_type="tool_call",
            tool_event=ToolEvent(
                tool_name=name,
                arguments={},
                status=StepStatus.SUCCESS if ok else StepStatus.FAILURE,
            ),
            status=StepStatus.SUCCESS if ok else StepStatus.FAILURE,
        )

    traces = [
        make_trace(steps=[tool_step("search", True), tool_step("search", True)]),
        make_trace(steps=[tool_step("search", False), tool_step("calc", True)]),
    ]
    score = compute_reliability_score(traces, "test-agent", window_days=7)
    assert "search" in score.tool_reliability
    assert abs(score.tool_reliability["search"] - 2 / 3) < 0.01
    assert score.tool_reliability["calc"] == 1.0


def test_retry_rate():
    retry_step = TraceStep(step_type="llm_call", status=StepStatus.RETRY)
    traces = [
        make_trace(steps=[retry_step]),
        make_trace(steps=[retry_step]),
        make_trace(),
        make_trace(),
    ]
    score = compute_reliability_score(traces, "test-agent", window_days=7)
    assert score.retry_rate == 0.5
