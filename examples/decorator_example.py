"""
Example using @trace_agent and @trace_tool decorators.
"""

import agentops
from agentops import trace_agent, trace_tool

agentops.init(endpoint="http://localhost:8000", agent_name="decorator-demo")


@trace_tool(name="web_search")
def search_web(query: str) -> list[str]:
    """Simulated web search tool."""
    return [f"Result 1 for {query}", f"Result 2 for {query}"]


@trace_tool(name="summarizer")
def summarize(text: str) -> str:
    """Simulated summarizer tool."""
    return f"Summary: {text[:100]}"


@trace_agent(name="research-agent", version="1.0")
def research(question: str) -> str:
    results = search_web(question)
    combined = " ".join(results)
    summary = summarize(combined)
    return summary


if __name__ == "__main__":
    answer = research("What is machine learning?")
    print(f"Answer: {answer}")
