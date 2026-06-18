const BASE = "/api/v1";

async function get<T>(path: string, params?: Record<string, string | number>): Promise<T> {
  const url = new URL(BASE + path, window.location.origin);
  if (params) {
    Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, String(v)));
  }
  const res = await fetch(url.toString());
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(BASE + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

export interface ReliabilityScore {
  agent_name: string;
  window_days: number;
  task_success_rate: number;
  recovery_rate: number;
  retry_rate: number;
  tool_reliability: Record<string, number>;
  failure_breakdown: Record<string, number>;
  total_traces: number;
}

export interface MetricsSummary {
  agent: string | null;
  window_days: number;
  total_traces: number;
  successes: number;
  failures: number;
  success_rate: number;
  avg_latency_ms: number;
  total_tokens: number;
  total_cost_usd: number;
  failure_breakdown: Record<string, number>;
}

export interface TimeseriesPoint {
  timestamp: string;
  total: number;
  successes: number;
  failures: number;
  success_rate: number;
}

export interface Trace {
  trace_id: string;
  session_id: string;
  agent_name: string;
  agent_version: string;
  task: string | null;
  status: string;
  failure_type: string | null;
  failure_message: string | null;
  total_latency_ms: number;
  total_tokens: number;
  total_cost_usd: number;
  started_at: string;
  steps?: unknown[];
}

export interface FailureCluster {
  cluster_id: string;
  agent_name: string;
  label: string;
  summary: string;
  failure_type: string | null;
  size: number;
  centroid_trace_id: string | null;
  created_at: string;
}

export const api = {
  getReliability: (agent: string, windowDays = 7) =>
    get<ReliabilityScore>("/metrics/reliability", { agent, window_days: windowDays }),

  getSummary: (agent?: string, windowDays = 7) =>
    get<MetricsSummary>("/metrics/summary", {
      ...(agent ? { agent } : {}),
      window_days: windowDays,
    }),

  getTimeseries: (agent?: string, windowDays = 30) =>
    get<TimeseriesPoint[]>("/metrics/timeseries", {
      ...(agent ? { agent } : {}),
      window_days: windowDays,
    }),

  listTraces: (agent?: string, status?: string, limit = 50) =>
    get<Trace[]>("/traces", {
      ...(agent ? { agent } : {}),
      ...(status ? { status } : {}),
      limit,
    }),

  getTrace: (traceId: string) => get<Trace>(`/traces/${traceId}`),

  listClusters: (agent?: string) =>
    get<FailureCluster[]>("/analysis/clusters", agent ? { agent } : {}),

  runClustering: (agent: string, windowDays = 30) =>
    post<FailureCluster[]>(`/analysis/cluster?agent=${agent}&window_days=${windowDays}`, {}),
};
