"""Integration tests for the FastAPI server (uses in-memory SQLite)."""

from __future__ import annotations

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from agentops.server.db.models import Base
from agentops.server.db.session import get_db
from agentops.server.main import app

# In-memory SQLite for tests
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


async def override_get_db():
    async with TestSessionLocal() as session:
        yield session


app.dependency_overrides[get_db] = override_get_db


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_ingest_trace(client):
    payload = {
        "trace_id": "trace-001",
        "session_id": "sess-001",
        "agent_name": "my-agent",
        "agent_version": "1.0",
        "status": "success",
        "steps": [],
        "started_at": "2026-06-01T12:00:00",
    }
    resp = await client.post("/api/v1/traces", json=payload)
    assert resp.status_code == 201
    assert resp.json()["trace_id"] == "trace-001"


@pytest.mark.asyncio
async def test_get_trace(client):
    payload = {
        "trace_id": "trace-002",
        "session_id": "sess-002",
        "agent_name": "my-agent",
        "status": "failure",
        "failure_message": "Connection timed out",
        "steps": [],
        "started_at": "2026-06-01T12:00:00",
    }
    await client.post("/api/v1/traces", json=payload)
    resp = await client.get("/api/v1/traces/trace-002")
    assert resp.status_code == 200
    data = resp.json()
    assert data["trace_id"] == "trace-002"
    assert data["status"] == "failure"


@pytest.mark.asyncio
async def test_list_traces(client):
    for i in range(3):
        await client.post(
            "/api/v1/traces",
            json={
                "trace_id": f"trace-list-{i}",
                "session_id": "sess",
                "agent_name": "list-agent",
                "status": "success",
                "steps": [],
                "started_at": "2026-06-01T12:00:00",
            },
        )
    resp = await client.get("/api/v1/traces", params={"agent": "list-agent"})
    assert resp.status_code == 200
    assert len(resp.json()) == 3


@pytest.mark.asyncio
async def test_metrics_summary(client):
    await client.post(
        "/api/v1/traces",
        json={
            "trace_id": "trace-m1",
            "session_id": "s",
            "agent_name": "metrics-agent",
            "status": "success",
            "steps": [],
            "started_at": "2026-06-18T00:00:00",
        },
    )
    resp = await client.get(
        "/api/v1/metrics/summary", params={"agent": "metrics-agent", "window_days": 30}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_traces"] == 1
    assert data["success_rate"] == 1.0
