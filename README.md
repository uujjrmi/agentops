# AgentOps

**Observability and reliability platform for AI agents.**

AgentOps gives developers production-grade visibility into LLM-powered agents — tracing every decision, tool call, and failure so you can understand, measure, and continuously improve agent behavior.

[![CI](https://github.com/uujjrmi/agentops/actions/workflows/ci.yml/badge.svg)](https://github.com/uujjrmi/agentops/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/agentops)](https://pypi.org/project/agentops/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)

---

## Why AgentOps?

Modern AI agents fail in ways that are hard to debug:

- **Hallucinations** – plausible but wrong outputs
- **Tool misuse** – wrong tool selected or invalid arguments
- **Infinite loops** – repeated reasoning with no progress
- **Retrieval failures** – missing or irrelevant context retrieved
- **Planning failures** – task abandoned despite available information
- **Infrastructure failures** – timeouts, unavailable APIs

AgentOps captures full execution traces, automatically detects these failure modes, clusters similar failures, and generates actionable reliability metrics — all in real time.

---

## Quick Start

### Install the SDK

```bash
pip install agentops
```

### Instrument your agent

```python
import agentops
from agentops import trace_agent, trace_tool

# Initialize (connects to local or hosted AgentOps server)
agentops.init(api_key="your-api-key", endpoint="http://localhost:8000")

@trace_agent(name="research-agent")
def run_agent(query: str) -> str:
    context = retrieve_context(query)
    answer = call_llm(query, context)
    return answer

@trace_tool(name="web-search")
def search(query: str) -> list[str]:
    ...
```

### Start the server

```bash
docker compose up -d
```

### Open the dashboard

```
http://localhost:3000
```

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Your AI Agent                        │
│              (instrumented with SDK)                    │
└──────────────────────┬──────────────────────────────────┘
                       │ OpenTelemetry traces
                       ▼
┌─────────────────────────────────────────────────────────┐
│                 AgentOps Server (FastAPI)                │
│  ┌─────────────┐  ┌──────────────┐  ┌───────────────┐  │
│  │  Trace API  │  │  Metrics API │  │  Analysis API │  │
│  └──────┬──────┘  └──────┬───────┘  └───────┬───────┘  │
│         └────────────────┼──────────────────┘          │
│                          ▼                              │
│  ┌────────────────────────────────────────────────────┐ │
│  │              Analysis Engine                       │ │
│  │  Failure Detection │ Clustering │ Scoring          │ │
│  └────────────────────────────────────────────────────┘ │
└──────────────────────┬──────────────────────────────────┘
                       │
          ┌────────────┼────────────┐
          ▼            ▼            ▼
     PostgreSQL      Redis        S3/Minio
     (traces)      (cache)       (artifacts)
```

---

## Features

| Feature | Status |
|---|---|
| Agent trace collection | ✅ |
| Tool call tracing | ✅ |
| Failure detection (6 types) | ✅ |
| Reliability scoring | ✅ |
| Failure clustering (HDBSCAN) | ✅ |
| Regression detection | ✅ |
| Evaluation generation | ✅ |
| REST API | ✅ |
| React dashboard | ✅ |
| CI/CD integration | ✅ |
| OpenTelemetry export | ✅ |

---

## Project Structure

```
agentops/
├── agentops/
│   ├── sdk/          # Python SDK (client, decorators, models)
│   ├── server/       # FastAPI backend
│   └── analysis/     # Failure detection, clustering, scoring
├── dashboard/        # React + TypeScript frontend
├── tests/            # Test suite
├── examples/         # Integration examples
└── docker-compose.yml
```

---

## Running Locally

### Prerequisites

- Python 3.10+
- Node.js 18+
- Docker + Docker Compose

### Backend

```bash
# Install dependencies
pip install -e ".[dev]"

# Start infrastructure
docker compose up postgres redis -d

# Run database migrations
agentops db migrate

# Start server
agentops serve --reload
```

### Frontend

```bash
cd dashboard
npm install
npm run dev
```

---

## CI/CD Integration

Add AgentOps regression detection to your pipeline:

```yaml
# .github/workflows/agent-reliability.yml
- name: Run reliability regression check
  run: |
    agentops compare \
      --baseline ${{ github.base_ref }} \
      --candidate ${{ github.sha }} \
      --fail-on-regression
```

---

## API Reference

### Ingest a trace

```bash
POST /api/v1/traces
Content-Type: application/json

{
  "session_id": "abc123",
  "agent_name": "research-agent",
  "steps": [...]
}
```

### Get reliability score

```bash
GET /api/v1/metrics/reliability?agent=research-agent&window=7d
```

### List failure clusters

```bash
GET /api/v1/analysis/clusters?agent=research-agent
```

---

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

---

## License

MIT — see [LICENSE](LICENSE).
