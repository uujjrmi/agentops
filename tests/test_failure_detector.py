"""Tests for the rule-based failure detector."""

import pytest

from agentops.analysis.failure_detector import FailureDetector
from agentops.sdk.models import FailureType, StepStatus, ToolEvent, TraceEvent, TraceStep


def make_trace(**kwargs) -> TraceEvent:
    defaults = dict(session_id="s1", agent_name="test-agent", status=StepStatus.FAILURE)
    defaults.update(kwargs)
    return TraceEvent(**defaults)


@pytest.fixture
def detector():
    return FailureDetector()


def test_no_failure_on_success(detector):
    trace = make_trace(status=StepStatus.SUCCESS)
    ft, msg = detector.detect(trace)
    assert ft is None
    assert msg is None


def test_infrastructure_timeout(detector):
    trace = make_trace(failure_message="Connection timed out after 30s")
    ft, msg = detector.detect(trace)
    assert ft == FailureType.INFRASTRUCTURE_FAILURE


def test_infrastructure_rate_limit(detector):
    trace = make_trace(failure_message="429 Too Many Requests: rate limit exceeded")
    ft, msg = detector.detect(trace)
    assert ft == FailureType.INFRASTRUCTURE_FAILURE


def test_infinite_loop_repeated_output(detector):
    steps = [
        TraceStep(step_type="llm_call", output="I need to search for more information")
        for _ in range(4)
    ]
    trace = make_trace(steps=steps)
    ft, msg = detector.detect(trace)
    assert ft == FailureType.INFINITE_LOOP


def test_infinite_loop_repeated_tool(detector):
    tool_steps = [
        TraceStep(
            step_type="tool_call",
            tool_event=ToolEvent(tool_name="web_search", arguments={"q": "foo"}),
            status=StepStatus.SUCCESS,
        )
        for _ in range(4)
    ]
    trace = make_trace(steps=tool_steps)
    ft, msg = detector.detect(trace)
    assert ft == FailureType.INFINITE_LOOP


def test_tool_misuse_high_failure_rate(detector):
    steps = [
        TraceStep(
            step_type="tool_call",
            tool_event=ToolEvent(
                tool_name="calculator",
                arguments={},
                error="Invalid argument: expected number",
            ),
            status=StepStatus.FAILURE,
        )
        for _ in range(3)
    ]
    trace = make_trace(steps=steps)
    ft, msg = detector.detect(trace)
    assert ft == FailureType.TOOL_MISUSE


def test_retrieval_failure_empty(detector):
    steps = [
        TraceStep(step_type="retrieval", output="[]"),
        TraceStep(step_type="retrieval", output="no results found"),
    ]
    trace = make_trace(steps=steps)
    ft, msg = detector.detect(trace)
    assert ft == FailureType.RETRIEVAL_FAILURE


def test_planning_failure_too_few_steps(detector):
    trace = make_trace(task="Write a comprehensive report", steps=[])
    ft, msg = detector.detect(trace)
    assert ft == FailureType.PLANNING_FAILURE


def test_hallucination_signal(detector):
    trace = make_trace(
        failure_message="I cannot verify this claim",
        steps=[TraceStep(step_type="llm_call", output="I cannot provide this information as an AI")],
    )
    ft, msg = detector.detect(trace)
    assert ft == FailureType.HALLUCINATION
