"""
AgentOps quickstart example.

Run the AgentOps server first:
    docker compose up -d
    agentops db migrate

Then run this script:
    python examples/quickstart.py
"""

import random
import time
import uuid

import agentops
from agentops.sdk.models import StepStatus, ToolEvent, TraceStep

# Initialize SDK
client = agentops.init(endpoint="http://localhost:8000", agent_name="demo-agent")

TOOLS = ["web_search", "calculator", "database_query", "file_reader"]


def simulate_tool_call(tool_name: str) -> ToolEvent:
    """Simulate a tool call with occasional failures."""
    time.sleep(random.uniform(0.01, 0.1))
    fails = random.random() < 0.15  # 15% failure rate
    return ToolEvent(
        tool_name=tool_name,
        arguments={"query": f"example query for {tool_name}"},
        output=None if fails else f"result from {tool_name}",
        error=f"Tool {tool_name} timed out" if fails else None,
        latency_ms=random.uniform(50, 500),
        status=StepStatus.FAILURE if fails else StepStatus.SUCCESS,
    )


def simulate_agent_run(task: str) -> None:
    session_id = str(uuid.uuid4())

    with client.trace(session_id=session_id, task=task) as trace:
        # LLM planning step
        client.add_llm_step(
            trace,
            prompt=f"Plan how to answer: {task}",
            response="I will use web_search then calculator to answer this.",
            prompt_tokens=random.randint(100, 300),
            completion_tokens=random.randint(50, 150),
            cost_usd=random.uniform(0.001, 0.01),
            latency_ms=random.uniform(200, 800),
        )

        # Tool calls
        num_tools = random.randint(1, 3)
        for _ in range(num_tools):
            tool = random.choice(TOOLS)
            tool_event = simulate_tool_call(tool)
            client.add_tool_step(trace, tool_event)

        # Final LLM synthesis
        fails = random.random() < 0.1
        if fails:
            raise RuntimeError("I cannot verify this claim — insufficient context")

        client.add_llm_step(
            trace,
            prompt="Synthesize tool outputs into final answer",
            response=f"Based on my research, here is the answer to: {task}",
            prompt_tokens=random.randint(200, 500),
            completion_tokens=random.randint(100, 300),
            cost_usd=random.uniform(0.002, 0.02),
            latency_ms=random.uniform(300, 1000),
        )


def main():
    tasks = [
        "What is the capital of France?",
        "Calculate compound interest on $10,000 at 5% for 3 years",
        "Summarize the latest news about AI",
        "Find all records in the orders table from last week",
        "What are the side effects of aspirin?",
    ]

    print("Simulating 20 agent runs…")
    for i in range(20):
        task = random.choice(tasks)
        try:
            simulate_agent_run(task)
            print(f"  [{i+1:02d}] ✓ {task[:50]}")
        except Exception as e:
            print(f"  [{i+1:02d}] ✗ {str(e)[:50]}")

    print("\nDone! View results at http://localhost:3000")

    score = client.get_reliability(window_days=1)
    if score:
        print(f"\nReliability score:")
        print(f"  Success rate: {score.get('task_success_rate', 0):.1%}")
        print(f"  Total traces: {score.get('total_traces', 0)}")


if __name__ == "__main__":
    main()
