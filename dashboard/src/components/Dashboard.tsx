import { useQuery } from "@tanstack/react-query";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";

const FAILURE_COLORS: Record<string, string> = {
  hallucination: "#f59e0b",
  tool_misuse: "#ef4444",
  infinite_loop: "#8b5cf6",
  retrieval_failure: "#3b82f6",
  planning_failure: "#ec4899",
  infrastructure_failure: "#6b7280",
};

function StatCard({
  label,
  value,
  sub,
  color = "text-white",
}: {
  label: string;
  value: string;
  sub?: string;
  color?: string;
}) {
  return (
    <div className="bg-gray-900 rounded-xl p-5 border border-gray-800">
      <p className="text-xs text-gray-400 uppercase tracking-wider mb-1">{label}</p>
      <p className={`text-3xl font-bold ${color}`}>{value}</p>
      {sub && <p className="text-xs text-gray-500 mt-1">{sub}</p>}
    </div>
  );
}

export default function Dashboard() {
  const { data: summary, isLoading: loadingSummary } = useQuery({
    queryKey: ["summary"],
    queryFn: () => api.getSummary(undefined, 7),
    refetchInterval: 30_000,
  });

  const { data: timeseries } = useQuery({
    queryKey: ["timeseries"],
    queryFn: () => api.getTimeseries(undefined, 30),
    refetchInterval: 60_000,
  });

  const failureData = summary
    ? Object.entries(summary.failure_breakdown).map(([name, count]) => ({ name, count }))
    : [];

  const timeseriesData = (timeseries ?? []).map((p) => ({
    date: p.timestamp.slice(0, 10),
    success_rate: +(p.success_rate * 100).toFixed(1),
    total: p.total,
  }));

  return (
    <div className="p-8">
      <div className="mb-6">
        <h1 className="text-2xl font-bold">Overview</h1>
        <p className="text-gray-400 text-sm mt-1">Last 7 days across all agents</p>
      </div>

      {/* Stat cards */}
      {loadingSummary ? (
        <p className="text-gray-500">Loading…</p>
      ) : summary ? (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
          <StatCard
            label="Success Rate"
            value={`${(summary.success_rate * 100).toFixed(1)}%`}
            color={summary.success_rate >= 0.9 ? "text-green-400" : "text-red-400"}
            sub={`${summary.successes} / ${summary.total_traces} traces`}
          />
          <StatCard
            label="Total Traces"
            value={summary.total_traces.toLocaleString()}
            sub="all agents"
          />
          <StatCard
            label="Avg Latency"
            value={`${summary.avg_latency_ms.toFixed(0)}ms`}
          />
          <StatCard
            label="Total Cost"
            value={`$${summary.total_cost_usd.toFixed(4)}`}
            sub={`${(summary.total_tokens / 1000).toFixed(0)}K tokens`}
          />
        </div>
      ) : null}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Timeseries */}
        <div className="bg-gray-900 rounded-xl border border-gray-800 p-5">
          <h2 className="text-sm font-medium text-gray-300 mb-4">Success Rate (30 days)</h2>
          {timeseriesData.length === 0 ? (
            <p className="text-gray-600 text-sm">No data yet</p>
          ) : (
            <ResponsiveContainer width="100%" height={220}>
              <AreaChart data={timeseriesData}>
                <defs>
                  <linearGradient id="srGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#6366f1" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#6b7280" }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#6b7280" }} unit="%" />
                <Tooltip
                  contentStyle={{ backgroundColor: "#111827", border: "1px solid #374151" }}
                  labelStyle={{ color: "#9ca3af" }}
                />
                <Area
                  type="monotone"
                  dataKey="success_rate"
                  stroke="#6366f1"
                  fill="url(#srGrad)"
                  name="Success %"
                />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* Failure breakdown */}
        <div className="bg-gray-900 rounded-xl border border-gray-800 p-5">
          <h2 className="text-sm font-medium text-gray-300 mb-4">Failure Breakdown</h2>
          {failureData.length === 0 ? (
            <p className="text-gray-600 text-sm">No failures recorded</p>
          ) : (
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={failureData} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" horizontal={false} />
                <XAxis type="number" tick={{ fontSize: 11, fill: "#6b7280" }} />
                <YAxis
                  dataKey="name"
                  type="category"
                  width={140}
                  tick={{ fontSize: 11, fill: "#9ca3af" }}
                />
                <Tooltip
                  contentStyle={{ backgroundColor: "#111827", border: "1px solid #374151" }}
                />
                <Bar dataKey="count" radius={[0, 4, 4, 0]}>
                  {failureData.map((entry) => (
                    <Cell
                      key={entry.name}
                      fill={FAILURE_COLORS[entry.name] ?? "#4b5563"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>
    </div>
  );
}
