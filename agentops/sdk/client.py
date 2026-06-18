"""AgentOps SDK client — sends telemetry to the AgentOps server."""

from __future__ import annotations

import asyncio
import logging
import time
from contextlib import contextmanager, asynccontextmanager
from typing import Any, Generator, AsyncGenerator

import httpx

from agentops.sdk.models import (
    AgentSession,
    StepStatus,
    TraceEvent,
    TraceStep,
    ToolEvent,
)

logger = logging.getLogger(__name__)


class AgentOpsClient:
    def __init__(
        self,
        api_key: str | None = None,
        endpoint: str = "http://localhost:8000",
        agent_name: str | None = None,
        timeout: float = 10.0,
    ) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.api_key = api_key
        self.agent_name = agent_name or "unnamed-agent"
        self.timeout = timeout
        self._http = httpx.Client(
            base_url=self.endpoint,
            headers=self._headers(),
            timeout=self.timeout,
        )
        self._async_http: httpx.AsyncClient | None = None

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["X-API-Key"] = self.api_key
        return h

    def start_session(self, metadata: dict[str, Any] | None = None) -> AgentSession:
        session = AgentSession(agent_name=self.agent_name, metadata=metadata or {})
        try:
            self._http.post("/api/v1/sessions", content=session.model_dump_json())
        except Exception as e:
            logger.warning("Failed to register session: %s", e)
        return session

    def ingest_trace(self, trace: TraceEvent) -> bool:
        try:
            resp = self._http.post("/api/v1/traces", content=trace.model_dump_json())
            return resp.is_success
        except Exception as e:
            logger.warning("Failed to ingest trace: %s", e)
            return False

    async def ingest_trace_async(self, trace: TraceEvent) -> bool:
        if self._async_http is None:
            self._async_http = httpx.AsyncClient(
                base_url=self.endpoint,
                headers=self._headers(),
                timeout=self.timeout,
            )
        try:
            resp = await self._async_http.post(
                "/api/v1/traces", content=trace.model_dump_json()
            )
            return resp.is_success
        except Exception as e:
            logger.warning("Failed to ingest trace (async): %s", e)
            return False

    @contextmanager
    def trace(
        self,
        session_id: str,
        task: str | None = None,
        agent_version: str = "unknown",
    ) -> Generator[TraceEvent, None, None]:
        trace = TraceEvent(
            session_id=session_id,
            agent_name=self.agent_name,
            agent_version=agent_version,
            task=task,
        )
        t0 = time.perf_counter()
        try:
            yield trace
            trace.status = StepStatus.SUCCESS
        except Exception as exc:
            trace.status = StepStatus.FAILURE
            trace.failure_message = str(exc)
            raise
        finally:
            trace.total_latency_ms = (time.perf_counter() - t0) * 1000
            trace.total_tokens = sum(
                s.prompt_tokens + s.completion_tokens for s in trace.steps
            )
            trace.total_cost_usd = sum(s.cost_usd for s in trace.steps)
            self.ingest_trace(trace)

    def add_llm_step(
        self,
        trace: TraceEvent,
        prompt: str,
        response: str,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        cost_usd: float = 0.0,
        latency_ms: float = 0.0,
        metadata: dict[str, Any] | None = None,
    ) -> TraceStep:
        step = TraceStep(
            step_type="llm_call",
            input=prompt,
            output=response,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=cost_usd,
            latency_ms=latency_ms,
            metadata=metadata or {},
        )
        trace.steps.append(step)
        return step

    def add_tool_step(
        self,
        trace: TraceEvent,
        tool_event: ToolEvent,
        input_text: str | None = None,
    ) -> TraceStep:
        step = TraceStep(
            step_type="tool_call",
            input=input_text,
            output=str(tool_event.output) if tool_event.output is not None else None,
            tool_event=tool_event,
            status=tool_event.status,
            latency_ms=tool_event.latency_ms,
        )
        trace.steps.append(step)
        return step

    def get_reliability(
        self, agent_name: str | None = None, window_days: int = 7
    ) -> dict[str, Any]:
        name = agent_name or self.agent_name
        try:
            resp = self._http.get(
                f"/api/v1/metrics/reliability",
                params={"agent": name, "window_days": window_days},
            )
            return resp.json()
        except Exception as e:
            logger.warning("Failed to fetch reliability: %s", e)
            return {}

    def close(self) -> None:
        self._http.close()
        if self._async_http:
            asyncio.get_event_loop().run_until_complete(self._async_http.aclose())
