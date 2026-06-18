"""Regression detection — compare two sets of traces (e.g. agent v1 vs v2)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Sequence

from agentops.sdk.models import FailureType, ReliabilityScore, StepStatus, TraceEvent
from agentops.analysis.scoring import compute_reliability_score


@dataclass
class RegressionReport:
    agent_name: str
    baseline_version: str
    candidate_version: str
    baseline_score: ReliabilityScore
    candidate_score: ReliabilityScore
    regressions: list[str] = field(default_factory=list)
    improvements: list[str] = field(default_factory=list)
    new_failure_types: list[str] = field(default_factory=list)
    resolved_failure_types: list[str] = field(default_factory=list)
    has_regression: bool = False
    generated_at: datetime = field(default_factory=datetime.utcnow)

    def summary(self) -> str:
        lines = [
            f"Regression Report: {self.agent_name}",
            f"  Baseline ({self.baseline_version}): success={self.baseline_score.task_success_rate:.1%}",
            f"  Candidate ({self.candidate_version}): success={self.candidate_score.task_success_rate:.1%}",
        ]
        if self.regressions:
            lines.append("  Regressions:")
            lines.extend(f"    - {r}" for r in self.regressions)
        if self.improvements:
            lines.append("  Improvements:")
            lines.extend(f"    + {i}" for i in self.improvements)
        if self.new_failure_types:
            lines.append(f"  New failure types: {self.new_failure_types}")
        return "\n".join(lines)


def detect_regression(
    baseline_traces: Sequence[TraceEvent],
    candidate_traces: Sequence[TraceEvent],
    agent_name: str,
    baseline_version: str = "baseline",
    candidate_version: str = "candidate",
    # Minimum drop in success rate to flag as regression
    success_rate_threshold: float = 0.05,
    # Minimum increase in latency (ms) to flag as regression
    latency_threshold_ms: float = 500.0,
) -> RegressionReport:
    baseline_score = compute_reliability_score(
        baseline_traces, agent_name, window_days=9999
    )
    candidate_score = compute_reliability_score(
        candidate_traces, agent_name, window_days=9999
    )

    regressions: list[str] = []
    improvements: list[str] = []

    # Success rate
    delta_sr = candidate_score.task_success_rate - baseline_score.task_success_rate
    if delta_sr < -success_rate_threshold:
        regressions.append(
            f"Task success rate dropped {abs(delta_sr):.1%} "
            f"({baseline_score.task_success_rate:.1%} → {candidate_score.task_success_rate:.1%})"
        )
    elif delta_sr > success_rate_threshold:
        improvements.append(
            f"Task success rate improved {delta_sr:.1%} "
            f"({baseline_score.task_success_rate:.1%} → {candidate_score.task_success_rate:.1%})"
        )

    # Retry rate
    if candidate_score.retry_rate > baseline_score.retry_rate + 0.1:
        regressions.append(
            f"Retry rate increased {candidate_score.retry_rate - baseline_score.retry_rate:.1%}"
        )

    # Latency
    baseline_avg_ms = _avg_latency(baseline_traces)
    candidate_avg_ms = _avg_latency(candidate_traces)
    if candidate_avg_ms - baseline_avg_ms > latency_threshold_ms:
        regressions.append(
            f"Average latency increased {candidate_avg_ms - baseline_avg_ms:.0f}ms "
            f"({baseline_avg_ms:.0f}ms → {candidate_avg_ms:.0f}ms)"
        )

    # New / resolved failure types
    baseline_failures = set(baseline_score.failure_breakdown.keys())
    candidate_failures = set(candidate_score.failure_breakdown.keys())
    new_failure_types = list(candidate_failures - baseline_failures)
    resolved_failure_types = list(baseline_failures - candidate_failures)
    if new_failure_types:
        regressions.append(f"New failure types introduced: {new_failure_types}")

    # Per-tool regression
    for tool, baseline_rel in baseline_score.tool_reliability.items():
        candidate_rel = candidate_score.tool_reliability.get(tool)
        if candidate_rel is not None and baseline_rel - candidate_rel > 0.1:
            regressions.append(
                f"Tool '{tool}' reliability dropped {baseline_rel - candidate_rel:.1%}"
            )

    return RegressionReport(
        agent_name=agent_name,
        baseline_version=baseline_version,
        candidate_version=candidate_version,
        baseline_score=baseline_score,
        candidate_score=candidate_score,
        regressions=regressions,
        improvements=improvements,
        new_failure_types=new_failure_types,
        resolved_failure_types=resolved_failure_types,
        has_regression=len(regressions) > 0,
    )


def generate_eval_cases(
    traces: Sequence[TraceEvent],
    max_cases: int = 100,
) -> list[dict]:
    """Convert failed traces into evaluation test cases."""
    failed = [t for t in traces if t.status == StepStatus.FAILURE]
    cases = []
    for trace in failed[:max_cases]:
        case = {
            "id": trace.trace_id,
            "agent": trace.agent_name,
            "task": trace.task,
            "failure_type": trace.failure_type.value if trace.failure_type else "unknown",
            "failure_message": trace.failure_message,
            "steps": [
                {
                    "type": s.step_type,
                    "input": s.input,
                    "output": s.output,
                    "status": s.status.value,
                }
                for s in trace.steps
            ],
            "expected_status": "success",
        }
        cases.append(case)
    return cases


def _avg_latency(traces: Sequence[TraceEvent]) -> float:
    if not traces:
        return 0.0
    return sum(t.total_latency_ms for t in traces) / len(traces)
