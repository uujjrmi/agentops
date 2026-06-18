"""AgentOps CLI."""

from __future__ import annotations

import asyncio
import json
import sys

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(name="agentops", help="AgentOps CLI — observability for AI agents")
console = Console()


@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", help="Host to bind"),
    port: int = typer.Option(8000, help="Port to bind"),
    reload: bool = typer.Option(False, help="Enable hot reload"),
    workers: int = typer.Option(1, help="Number of worker processes"),
) -> None:
    """Start the AgentOps server."""
    import uvicorn

    uvicorn.run(
        "agentops.server.main:app",
        host=host,
        port=port,
        reload=reload,
        workers=workers if not reload else 1,
    )


@app.command()
def db() -> None:
    """Run database migrations (creates tables)."""

    async def _migrate() -> None:
        from agentops.server.db.session import create_tables
        await create_tables()
        console.print("[green]✓ Database tables created/updated.[/green]")

    asyncio.run(_migrate())


@app.command()
def status(
    endpoint: str = typer.Option("http://localhost:8000", envvar="AGENTOPS_ENDPOINT"),
) -> None:
    """Check AgentOps server health."""
    import httpx

    try:
        resp = httpx.get(f"{endpoint}/health", timeout=5)
        data = resp.json()
        console.print(f"[green]✓ Server healthy[/green] — version {data.get('version')}")
    except Exception as e:
        console.print(f"[red]✗ Server unreachable: {e}[/red]")
        raise typer.Exit(code=1)


@app.command()
def reliability(
    agent: str = typer.Argument(..., help="Agent name"),
    window: int = typer.Option(7, help="Window in days"),
    endpoint: str = typer.Option("http://localhost:8000", envvar="AGENTOPS_ENDPOINT"),
) -> None:
    """Show reliability score for an agent."""
    import httpx

    try:
        resp = httpx.get(
            f"{endpoint}/api/v1/metrics/reliability",
            params={"agent": agent, "window_days": window},
            timeout=10,
        )
        data = resp.json()
        table = Table(title=f"Reliability: {agent} ({window}d)")
        table.add_column("Metric")
        table.add_column("Value")
        table.add_row("Task Success Rate", f"{data.get('task_success_rate', 0):.1%}")
        table.add_row("Recovery Rate", f"{data.get('recovery_rate', 0):.1%}")
        table.add_row("Retry Rate", f"{data.get('retry_rate', 0):.1%}")
        table.add_row("Total Traces", str(data.get("total_traces", 0)))
        console.print(table)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(code=1)


@app.command()
def compare(
    agent: str = typer.Option(..., help="Agent name"),
    baseline: str = typer.Option(..., help="Baseline version"),
    candidate: str = typer.Option(..., help="Candidate version"),
    fail_on_regression: bool = typer.Option(False, help="Exit 1 if regression detected"),
    endpoint: str = typer.Option("http://localhost:8000", envvar="AGENTOPS_ENDPOINT"),
) -> None:
    """Compare two agent versions for reliability regression."""
    import httpx

    try:
        resp = httpx.post(
            f"{endpoint}/api/v1/analysis/regression",
            params={
                "agent": agent,
                "baseline_version": baseline,
                "candidate_version": candidate,
            },
            timeout=30,
        )
        data = resp.json()
        console.print(data.get("summary", "No summary available"))
        if data.get("has_regression") and fail_on_regression:
            raise typer.Exit(code=1)
    except typer.Exit:
        raise
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
