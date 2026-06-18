"""Rule-based and heuristic failure detection for agent traces."""

from __future__ import annotations

import re
from collections import Counter
from typing import Sequence

from agentops.sdk.models import FailureType, StepStatus, TraceEvent, TraceStep


# Patterns that suggest hallucinated tool arguments or made-up facts
_HALLUCINATION_PATTERNS = [
    re.compile(r"\b(I cannot|I don't know|I'm not sure|as an AI)\b", re.I),
    re.compile(r"\b(fictional|hypothetical|imaginary|made-up)\b", re.I),
]

# Patterns that suggest an infrastructure failure
_INFRA_ERROR_PATTERNS = [
    re.compile(r"\b(timeout|timed out|connection refused|503|502|504)\b", re.I),
    re.compile(r"\b(rate limit|quota exceeded|too many requests)\b", re.I),
    re.compile(r"\b(unavailable|unreachable|ECONNREFUSED)\b", re.I),
]


class FailureDetector:
    """Inspects a TraceEvent and returns the most likely FailureType (or None)."""

    # Threshold for loop detection — same step output repeated N times
    LOOP_THRESHOLD = 3
    # Tool failure rate that triggers tool_misuse classification
    TOOL_FAILURE_THRESHOLD = 0.5

    def detect(self, trace: TraceEvent) -> tuple[FailureType | None, str | None]:
        """Return (failure_type, explanation) or (None, None) if no failure detected."""
        if trace.status == StepStatus.SUCCESS:
            return None, None

        checks = [
            self._check_infrastructure,
            self._check_infinite_loop,
            self._check_tool_misuse,
            self._check_retrieval_failure,
            self._check_planning_failure,
            self._check_hallucination,
        ]
        for check in checks:
            ft, msg = check(trace)
            if ft is not None:
                return ft, msg

        return None, trace.failure_message

    # ------------------------------------------------------------------
    # Individual detectors
    # ------------------------------------------------------------------

    def _check_infrastructure(
        self, trace: TraceEvent
    ) -> tuple[FailureType | None, str | None]:
        text = self._all_text(trace)
        for pat in _INFRA_ERROR_PATTERNS:
            m = pat.search(text)
            if m:
                return FailureType.INFRASTRUCTURE_FAILURE, f"Infrastructure signal: '{m.group()}'"
        # Explicit timeout steps
        timeout_steps = [s for s in trace.steps if s.status == StepStatus.TIMEOUT]
        if timeout_steps:
            return FailureType.INFRASTRUCTURE_FAILURE, f"{len(timeout_steps)} step(s) timed out"
        return None, None

    def _check_infinite_loop(
        self, trace: TraceEvent
    ) -> tuple[FailureType | None, str | None]:
        outputs = [s.output for s in trace.steps if s.output]
        if not outputs:
            return None, None
        counts = Counter(outputs)
        most_common, n = counts.most_common(1)[0]
        if n >= self.LOOP_THRESHOLD:
            return (
                FailureType.INFINITE_LOOP,
                f"Step output repeated {n} times: '{most_common[:80]}...'",
            )
        # Check for repeating tool call patterns
        tool_names = [
            s.tool_event.tool_name for s in trace.steps if s.tool_event
        ]
        if len(tool_names) >= self.LOOP_THRESHOLD:
            tool_counts = Counter(tool_names)
            for tool, cnt in tool_counts.items():
                if cnt >= self.LOOP_THRESHOLD:
                    return (
                        FailureType.INFINITE_LOOP,
                        f"Tool '{tool}' called {cnt} times — possible loop",
                    )
        return None, None

    def _check_tool_misuse(
        self, trace: TraceEvent
    ) -> tuple[FailureType | None, str | None]:
        tool_steps = [s for s in trace.steps if s.tool_event]
        if not tool_steps:
            return None, None
        failed = [s for s in tool_steps if s.status == StepStatus.FAILURE]
        rate = len(failed) / len(tool_steps)
        if rate >= self.TOOL_FAILURE_THRESHOLD:
            failed_names = [s.tool_event.tool_name for s in failed if s.tool_event]
            return (
                FailureType.TOOL_MISUSE,
                f"{len(failed)}/{len(tool_steps)} tool calls failed: {failed_names}",
            )
        # Check for argument validation errors
        for step in tool_steps:
            if step.tool_event and step.tool_event.error:
                err = step.tool_event.error.lower()
                if any(k in err for k in ("invalid argument", "validation error", "missing required")):
                    return (
                        FailureType.TOOL_MISUSE,
                        f"Tool argument error in '{step.tool_event.tool_name}': {step.tool_event.error}",
                    )
        return None, None

    def _check_retrieval_failure(
        self, trace: TraceEvent
    ) -> tuple[FailureType | None, str | None]:
        retrieval_steps = [s for s in trace.steps if s.step_type == "retrieval"]
        if not retrieval_steps:
            return None, None
        empty = [s for s in retrieval_steps if not s.output or s.output.strip() == "[]"]
        if empty:
            return (
                FailureType.RETRIEVAL_FAILURE,
                f"{len(empty)} retrieval step(s) returned no results",
            )
        # Check for "no results" style outputs
        for step in retrieval_steps:
            if step.output and any(
                phrase in step.output.lower()
                for phrase in ("no results", "not found", "empty", "none")
            ):
                return FailureType.RETRIEVAL_FAILURE, f"Retrieval returned: '{step.output[:80]}'"
        return None, None

    def _check_planning_failure(
        self, trace: TraceEvent
    ) -> tuple[FailureType | None, str | None]:
        # Fewer than 2 steps on a multi-step task suggests abandoned planning
        if trace.task and len(trace.steps) <= 1:
            return (
                FailureType.PLANNING_FAILURE,
                "Task abandoned after fewer than 2 steps",
            )
        # Explicit failure message mentioning planning
        if trace.failure_message:
            msg_lower = trace.failure_message.lower()
            if any(k in msg_lower for k in ("plan", "task incomplete", "unable to complete", "stuck")):
                return FailureType.PLANNING_FAILURE, trace.failure_message
        return None, None

    def _check_hallucination(
        self, trace: TraceEvent
    ) -> tuple[FailureType | None, str | None]:
        text = self._all_text(trace)
        for pat in _HALLUCINATION_PATTERNS:
            m = pat.search(text)
            if m:
                return FailureType.HALLUCINATION, f"Hallucination signal: '{m.group()}'"
        return None, None

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _all_text(self, trace: TraceEvent) -> str:
        parts: list[str] = []
        if trace.failure_message:
            parts.append(trace.failure_message)
        for step in trace.steps:
            if step.output:
                parts.append(step.output)
            if step.tool_event and step.tool_event.error:
                parts.append(step.tool_event.error)
        return " ".join(parts)
