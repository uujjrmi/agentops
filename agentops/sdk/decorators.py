"""Decorators for zero-friction agent and tool instrumentation."""

from __future__ import annotations

import functools
import inspect
import time
import uuid
from typing import Any, Callable, TypeVar

from agentops.sdk.models import StepStatus, ToolEvent, TraceEvent, TraceStep

F = TypeVar("F", bound=Callable[..., Any])


def trace_agent(
    name: str | None = None,
    version: str = "unknown",
    capture_args: bool = True,
) -> Callable[[F], F]:
    """Decorator that wraps an agent function and emits a full trace."""

    def decorator(fn: F) -> F:
        agent_name = name or fn.__name__

        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                from agentops import get_client

                client = get_client()
                session_id = str(uuid.uuid4())
                task = str(args[0]) if args and capture_args else None
                trace = TraceEvent(
                    session_id=session_id,
                    agent_name=agent_name,
                    agent_version=version,
                    task=task,
                )
                t0 = time.perf_counter()
                try:
                    result = await fn(*args, **kwargs)
                    trace.status = StepStatus.SUCCESS
                    return result
                except Exception as exc:
                    trace.status = StepStatus.FAILURE
                    trace.failure_message = str(exc)
                    raise
                finally:
                    trace.total_latency_ms = (time.perf_counter() - t0) * 1000
                    await client.ingest_trace_async(trace)

            return async_wrapper  # type: ignore
        else:
            @functools.wraps(fn)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                from agentops import get_client

                client = get_client()
                session_id = str(uuid.uuid4())
                task = str(args[0]) if args and capture_args else None
                trace = TraceEvent(
                    session_id=session_id,
                    agent_name=agent_name,
                    agent_version=version,
                    task=task,
                )
                t0 = time.perf_counter()
                try:
                    result = fn(*args, **kwargs)
                    trace.status = StepStatus.SUCCESS
                    return result
                except Exception as exc:
                    trace.status = StepStatus.FAILURE
                    trace.failure_message = str(exc)
                    raise
                finally:
                    trace.total_latency_ms = (time.perf_counter() - t0) * 1000
                    client.ingest_trace(trace)

            return sync_wrapper  # type: ignore

    return decorator


def trace_tool(
    name: str | None = None,
    capture_output: bool = True,
) -> Callable[[F], F]:
    """Decorator that wraps a tool function and emits a ToolEvent within the active trace."""

    def decorator(fn: F) -> F:
        tool_name = name or fn.__name__

        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                t0 = time.perf_counter()
                error: str | None = None
                output: Any = None
                try:
                    output = await fn(*args, **kwargs)
                    return output
                except Exception as exc:
                    error = str(exc)
                    raise
                finally:
                    latency_ms = (time.perf_counter() - t0) * 1000
                    _emit_tool_event(tool_name, kwargs, output, error, latency_ms, capture_output)

            return async_wrapper  # type: ignore
        else:
            @functools.wraps(fn)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                t0 = time.perf_counter()
                error: str | None = None
                output: Any = None
                try:
                    output = fn(*args, **kwargs)
                    return output
                except Exception as exc:
                    error = str(exc)
                    raise
                finally:
                    latency_ms = (time.perf_counter() - t0) * 1000
                    _emit_tool_event(tool_name, kwargs, output, error, latency_ms, capture_output)

            return sync_wrapper  # type: ignore

    return decorator


def _emit_tool_event(
    tool_name: str,
    arguments: dict[str, Any],
    output: Any,
    error: str | None,
    latency_ms: float,
    capture_output: bool,
) -> None:
    """Best-effort tool event emission — never raises."""
    try:
        from agentops import get_client
        client = get_client()
        event = ToolEvent(
            tool_name=tool_name,
            arguments=arguments,
            output=output if capture_output else None,
            error=error,
            latency_ms=latency_ms,
            status=StepStatus.FAILURE if error else StepStatus.SUCCESS,
        )
        # Tool events are attached to traces via context in production integrations.
        # Here we emit a standalone minimal trace for the tool call.
        import uuid
        trace = TraceEvent(
            session_id=str(uuid.uuid4()),
            agent_name="tool",
            steps=[
                TraceStep(
                    step_type="tool_call",
                    tool_event=event,
                    status=event.status,
                    latency_ms=latency_ms,
                )
            ],
            status=event.status,
            total_latency_ms=latency_ms,
        )
        client.ingest_trace(trace)
    except Exception:
        pass
