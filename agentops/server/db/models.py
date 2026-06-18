"""SQLAlchemy ORM models."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class AgentSessionORM(Base):
    __tablename__ = "agent_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(String(64), unique=True, nullable=False, index=True)
    agent_name = Column(String(128), nullable=False, index=True)
    agent_version = Column(String(64), default="unknown")
    user_id = Column(String(128), nullable=True)
    metadata_ = Column("metadata", JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)

    traces = relationship("TraceORM", back_populates="session", lazy="select")


class TraceORM(Base):
    __tablename__ = "traces"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trace_id = Column(String(64), unique=True, nullable=False, index=True)
    session_id = Column(String(64), ForeignKey("agent_sessions.session_id"), index=True)
    agent_name = Column(String(128), nullable=False, index=True)
    agent_version = Column(String(64), default="unknown")
    task = Column(Text, nullable=True)
    status = Column(String(32), nullable=False, default="success")
    failure_type = Column(String(64), nullable=True)
    failure_message = Column(Text, nullable=True)
    total_latency_ms = Column(Float, default=0.0)
    total_tokens = Column(Integer, default=0)
    total_cost_usd = Column(Float, default=0.0)
    metadata_ = Column("metadata", JSON, default=dict)
    started_at = Column(DateTime, default=datetime.utcnow)
    ended_at = Column(DateTime, nullable=True)
    steps_json = Column(JSON, default=list)

    session = relationship("AgentSessionORM", back_populates="traces")


class FailureClusterORM(Base):
    __tablename__ = "failure_clusters"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cluster_id = Column(String(64), unique=True, nullable=False, index=True)
    agent_name = Column(String(128), nullable=False, index=True)
    label = Column(String(256), nullable=False)
    summary = Column(Text, nullable=True)
    failure_type = Column(String(64), nullable=True)
    size = Column(Integer, default=0)
    trace_ids = Column(JSON, default=list)
    centroid_trace_id = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
