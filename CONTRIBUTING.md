# Contributing to AgentOps

Thanks for your interest in contributing!

## Development Setup

```bash
git clone https://github.com/uujjrmi/agentops.git
cd agentops
pip install -e ".[dev]"
docker compose up postgres redis -d
```

## Running Tests

```bash
pip install aiosqlite  # needed for in-memory SQLite tests
pytest tests/ -v
```

## Code Style

```bash
ruff check agentops/ tests/
ruff format agentops/ tests/
```

## Submitting a PR

1. Fork the repo and create a feature branch
2. Write tests for your change
3. Ensure `pytest` and `ruff check` pass
4. Open a pull request with a clear description

## Areas for Contribution

- New failure detection heuristics (`agentops/analysis/failure_detector.py`)
- OpenTelemetry collector integration
- Additional dashboard views
- LangChain / LlamaIndex / CrewAI SDK adapters
- Kafka streaming support
- Documentation and examples
