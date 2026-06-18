"""AgentOps: Observability and reliability platform for AI agents."""

from agentops.sdk.client import AgentOpsClient
from agentops.sdk.decorators import trace_agent, trace_tool
from agentops.sdk.models import TraceEvent, ToolEvent, AgentSession

__version__ = "0.1.0"

_client: AgentOpsClient | None = None


def init(
    api_key: str | None = None,
    endpoint: str = "http://localhost:8000",
    agent_name: str | None = None,
) -> AgentOpsClient:
    global _client
    _client = AgentOpsClient(api_key=api_key, endpoint=endpoint, agent_name=agent_name)
    return _client


def get_client() -> AgentOpsClient:
    if _client is None:
        raise RuntimeError("AgentOps not initialized. Call agentops.init() first.")
    return _client


__all__ = [
    "init",
    "get_client",
    "trace_agent",
    "trace_tool",
    "AgentOpsClient",
    "TraceEvent",
    "ToolEvent",
    "AgentSession",
]
