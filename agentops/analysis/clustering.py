"""Embedding-based failure clustering using SentenceTransformers + HDBSCAN."""

from __future__ import annotations

import logging
import uuid
from typing import Sequence

import numpy as np

from agentops.sdk.models import FailureCluster, FailureType, StepStatus, TraceEvent

logger = logging.getLogger(__name__)

# Cluster label templates keyed by dominant failure type
_CLUSTER_LABELS: dict[str | None, str] = {
    FailureType.HALLUCINATION: "Hallucination cluster",
    FailureType.TOOL_MISUSE: "Tool misuse cluster",
    FailureType.INFINITE_LOOP: "Infinite loop cluster",
    FailureType.RETRIEVAL_FAILURE: "Retrieval failure cluster",
    FailureType.PLANNING_FAILURE: "Planning failure cluster",
    FailureType.INFRASTRUCTURE_FAILURE: "Infrastructure failure cluster",
    None: "Uncategorized failure cluster",
}


def _trace_to_text(trace: TraceEvent) -> str:
    """Convert a trace to a text representation for embedding."""
    parts = [f"agent:{trace.agent_name}"]
    if trace.task:
        parts.append(f"task:{trace.task}")
    if trace.failure_message:
        parts.append(f"error:{trace.failure_message}")
    if trace.failure_type:
        parts.append(f"type:{trace.failure_type.value}")
    for step in trace.steps:
        if step.step_type:
            parts.append(f"step:{step.step_type}")
        if step.tool_event:
            parts.append(f"tool:{step.tool_event.tool_name}")
            if step.tool_event.error:
                parts.append(f"tool_error:{step.tool_event.error[:100]}")
    return " ".join(parts)


class FailureClusterer:
    """
    Clusters failed traces by semantic similarity.

    Requires: sentence-transformers, hdbscan, scikit-learn
    Falls back to keyword-based grouping if embedding model unavailable.
    """

    def __init__(
        self,
        model_name: str = "all-MiniLM-L6-v2",
        min_cluster_size: int = 2,
        min_samples: int = 1,
    ) -> None:
        self.model_name = model_name
        self.min_cluster_size = min_cluster_size
        self.min_samples = min_samples
        self._model = None

    def _load_model(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer(self.model_name)
            except ImportError:
                logger.warning("sentence-transformers not available; using fallback clustering")
        return self._model

    def cluster(
        self,
        traces: Sequence[TraceEvent],
        agent_name: str,
    ) -> list[FailureCluster]:
        failed = [t for t in traces if t.status == StepStatus.FAILURE]
        if len(failed) < self.min_cluster_size:
            return []

        texts = [_trace_to_text(t) for t in failed]

        model = self._load_model()
        if model is not None:
            return self._cluster_with_embeddings(failed, texts, agent_name, model)
        return self._cluster_fallback(failed, agent_name)

    def _cluster_with_embeddings(
        self,
        traces: list[TraceEvent],
        texts: list[str],
        agent_name: str,
        model,
    ) -> list[FailureCluster]:
        try:
            import hdbscan
            from sklearn.preprocessing import normalize

            embeddings = model.encode(texts, show_progress_bar=False)
            embeddings = normalize(embeddings)

            clusterer = hdbscan.HDBSCAN(
                min_cluster_size=self.min_cluster_size,
                min_samples=self.min_samples,
                metric="euclidean",
            )
            labels = clusterer.fit_predict(embeddings)
            return self._build_clusters(traces, labels, agent_name)
        except Exception as e:
            logger.warning("Embedding clustering failed: %s — using fallback", e)
            return self._cluster_fallback(traces, agent_name)

    def _cluster_fallback(
        self,
        traces: list[TraceEvent],
        agent_name: str,
    ) -> list[FailureCluster]:
        """Group by failure type when embeddings are unavailable."""
        from collections import defaultdict

        groups: dict[str, list[TraceEvent]] = defaultdict(list)
        for t in traces:
            key = t.failure_type.value if t.failure_type else "unknown"
            groups[key].append(t)

        clusters: list[FailureCluster] = []
        for label_int, (key, group) in enumerate(groups.items()):
            ft = FailureType(key) if key != "unknown" else None
            clusters.append(
                FailureCluster(
                    cluster_id=str(uuid.uuid4()),
                    agent_name=agent_name,
                    label=_CLUSTER_LABELS.get(ft, "Failure cluster"),
                    summary=f"{len(group)} failures of type '{key}'",
                    trace_ids=[t.trace_id for t in group],
                    failure_type=ft,
                    size=len(group),
                    centroid_trace_id=group[0].trace_id,
                )
            )
        return clusters

    def _build_clusters(
        self,
        traces: list[TraceEvent],
        labels: "np.ndarray",
        agent_name: str,
    ) -> list[FailureCluster]:
        from collections import Counter, defaultdict

        cluster_map: dict[int, list[TraceEvent]] = defaultdict(list)
        for trace, label in zip(traces, labels):
            if label != -1:  # -1 = noise in HDBSCAN
                cluster_map[int(label)].append(trace)

        clusters: list[FailureCluster] = []
        for label_id, group in cluster_map.items():
            # Dominant failure type
            ft_counts = Counter(t.failure_type for t in group if t.failure_type)
            dominant_ft = ft_counts.most_common(1)[0][0] if ft_counts else None
            label_str = _CLUSTER_LABELS.get(dominant_ft, "Failure cluster")
            summary = self._summarize_cluster(group)
            clusters.append(
                FailureCluster(
                    cluster_id=str(uuid.uuid4()),
                    agent_name=agent_name,
                    label=f"{label_str} #{label_id}",
                    summary=summary,
                    trace_ids=[t.trace_id for t in group],
                    failure_type=dominant_ft,
                    size=len(group),
                    centroid_trace_id=group[0].trace_id,
                )
            )
        return sorted(clusters, key=lambda c: c.size, reverse=True)

    def _summarize_cluster(self, group: list[TraceEvent]) -> str:
        messages = [t.failure_message for t in group if t.failure_message]
        if not messages:
            return f"Cluster of {len(group)} failures"
        # Simple extractive summary: most common tokens
        from collections import Counter
        words = " ".join(messages).lower().split()
        stop = {"the", "a", "an", "in", "of", "to", "and", "or", "is", "was", "for"}
        top = [w for w, _ in Counter(w for w in words if w not in stop).most_common(8)]
        return f"{len(group)} failures — common terms: {', '.join(top)}"
