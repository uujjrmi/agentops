import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api, Trace } from "../api/client";
import { formatDistanceToNow } from "date-fns";

const STATUS_COLORS: Record<string, string> = {
  success: "bg-green-900/50 text-green-400",
  failure: "bg-red-900/50 text-red-400",
  retry: "bg-yellow-900/50 text-yellow-400",
  timeout: "bg-orange-900/50 text-orange-400",
};

export default function TraceList() {
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [agentFilter, setAgentFilter] = useState<string>("");

  const { data: traces = [], isLoading } = useQuery({
    queryKey: ["traces", statusFilter, agentFilter],
    queryFn: () => api.listTraces(agentFilter || undefined, statusFilter || undefined, 100),
    refetchInterval: 15_000,
  });

  return (
    <div className="p-8">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Traces</h1>
          <p className="text-gray-400 text-sm mt-1">All agent execution traces</p>
        </div>
        <div className="flex gap-3">
          <input
            className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-500 focus:outline-none focus:border-indigo-500"
            placeholder="Filter by agent…"
            value={agentFilter}
            onChange={(e) => setAgentFilter(e.target.value)}
          />
          <select
            className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-indigo-500"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All statuses</option>
            <option value="success">Success</option>
            <option value="failure">Failure</option>
          </select>
        </div>
      </div>

      {isLoading ? (
        <p className="text-gray-500">Loading…</p>
      ) : traces.length === 0 ? (
        <div className="bg-gray-900 rounded-xl border border-gray-800 p-12 text-center">
          <p className="text-gray-500">No traces found. Start an agent to see data here.</p>
        </div>
      ) : (
        <div className="bg-gray-900 rounded-xl border border-gray-800 overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-800 text-gray-400 text-xs uppercase tracking-wider">
                <th className="px-4 py-3 text-left">Trace ID</th>
                <th className="px-4 py-3 text-left">Agent</th>
                <th className="px-4 py-3 text-left">Task</th>
                <th className="px-4 py-3 text-left">Status</th>
                <th className="px-4 py-3 text-left">Failure</th>
                <th className="px-4 py-3 text-right">Latency</th>
                <th className="px-4 py-3 text-right">Tokens</th>
                <th className="px-4 py-3 text-right">When</th>
              </tr>
            </thead>
            <tbody>
              {traces.map((t: Trace) => (
                <tr
                  key={t.trace_id}
                  className="border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors"
                >
                  <td className="px-4 py-3">
                    <Link
                      to={`/traces/${t.trace_id}`}
                      className="font-mono text-xs text-indigo-400 hover:text-indigo-300"
                    >
                      {t.trace_id.slice(0, 12)}…
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-gray-300">{t.agent_name}</td>
                  <td className="px-4 py-3 text-gray-400 max-w-[200px] truncate">
                    {t.task ?? "—"}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`px-2 py-0.5 rounded text-xs font-medium ${STATUS_COLORS[t.status] ?? "bg-gray-800 text-gray-400"}`}
                    >
                      {t.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-gray-500 text-xs">{t.failure_type ?? "—"}</td>
                  <td className="px-4 py-3 text-right text-gray-400">
                    {t.total_latency_ms.toFixed(0)}ms
                  </td>
                  <td className="px-4 py-3 text-right text-gray-400">
                    {t.total_tokens.toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-right text-gray-500 text-xs">
                    {formatDistanceToNow(new Date(t.started_at), { addSuffix: true })}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
