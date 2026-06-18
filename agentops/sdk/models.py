"""Pydantic models for AgentOps telemetry."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class FailureType(str, Enum):
    HALLUCINATION = "hallucination"
    TOOL_MISUSE = "tool_misuse"
    INFINITE_LOOP = "infinite_loop"
    RETRIEVAL_FAILURE = "retrieval_failure"
    PLANNING_FAILURE = "planning_failure"
    INFRASTRUCTURE_FAILURE = "infrastructure_failure"


class StepStatus(str, Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    RETRY = "retry"
    TIMEOUT = "timeout"
    SKIPPED = "skipped"


class ToolEvent(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    output: Any = None
    error: str | None = None
    latency_ms: float = 0.0
    status: StepStatus = StepStatus.SUCCESS
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class TraceStep(BaseModel):
    step_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    step_type: str  # "llm_call", "tool_call", "retrieval", "planning"
    input: str | None = None
    output: str | None = None
    tool_event: ToolEvent | None = None
    status: StepStatus = StepStatus.SUCCESS
    latency_ms: float = 0.0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class TraceEvent(BaseModel):
    trace_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    agent_name: str
    agent_version: str = "unknown"
    task: str | None = None
    steps: list[TraceStep] = Field(default_factory=list)
    status: StepStatus = StepStatus.SUCCESS
    failure_type: FailureType | None = None
    failure_message: str | None = None
    total_latency_ms: float = 0.0
    total_tokens: int = 0
    total_cost_usd: float = 0.0
    metadata: dict[str, Any] = Field(default_factory=dict)
    started_at: datetime = Field(default_factory=datetime.utcnow)
    ended_at: datetime | None = None


class AgentSession(BaseModel):
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    agent_name: str
    agent_version: str = "unknown"
    user_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class ReliabilityScore(BaseModel):
    agent_name: str
    window_days: int
    task_success_rate: float
    recovery_rate: float
    retry_rate: float
    tool_reliability: dict[str, float] = Field(default_factory=dict)
    failure_breakdown: dict[str, int] = Field(default_factory=dict)
    total_traces: int
    computed_at: datetime = Field(default_factory=datetime.utcnow)


class FailureCluster(BaseModel):
    cluster_id: str
    agent_name: str
    label: str
    summary: str
    trace_ids: list[str]
    failure_type: FailureType | None = None
    size: int
    centroid_trace_id: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
