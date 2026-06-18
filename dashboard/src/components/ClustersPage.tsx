import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api, FailureCluster } from "../api/client";
import { RefreshCw } from "lucide-react";

const FAILURE_BADGES: Record<string, string> = {
  hallucination: "bg-yellow-900/50 text-yellow-400",
  tool_misuse: "bg-red-900/50 text-red-400",
  infinite_loop: "bg-purple-900/50 text-purple-400",
  retrieval_failure: "bg-blue-900/50 text-blue-400",
  planning_failure: "bg-pink-900/50 text-pink-400",
  infrastructure_failure: "bg-gray-700/50 text-gray-400",
};

export default function ClustersPage() {
  const [agent, setAgent] = useState("");
  const queryClient = useQueryClient();

  const { data: clusters = [], isLoading } = useQuery({
    queryKey: ["clusters", agent],
    queryFn: () => api.listClusters(agent || undefined),
    refetchInterval: 60_000,
  });

  const { mutate: runClustering, isPending } = useMutation({
    mutationFn: () => api.runClustering(agent, 30),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["clusters"] }),
  });

  return (
    <div className="p-8">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Failure Clusters</h1>
          <p className="text-gray-400 text-sm mt-1">
            Semantically grouped failure traces
          </p>
        </div>
        <div className="flex gap-3">
          <input
            className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-500 focus:outline-none focus:border-indigo-500"
            placeholder="Agent name (required)"
            value={agent}
            onChange={(e) => setAgent(e.target.value)}
          />
          <button
            onClick={() => runClustering()}
            disabled={!agent || isPending}
            className="flex items-center gap-2 bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white rounded-lg px-4 py-2 text-sm transition-colors"
          >
            <RefreshCw size={14} className={isPending ? "animate-spin" : ""} />
            {isPending ? "Clustering…" : "Run Clustering"}
          </button>
        </div>
      </div>

      {isLoading ? (
        <p className="text-gray-500">Loading…</p>
      ) : clusters.length === 0 ? (
        <div className="bg-gray-900 rounded-xl border border-gray-800 p-12 text-center">
          <p className="text-gray-500">
            No clusters yet. Enter an agent name and click "Run Clustering".
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {clusters.map((c: FailureCluster) => (
            <div key={c.cluster_id} className="bg-gray-900 rounded-xl border border-gray-800 p-5">
              <div className="flex items-start justify-between gap-2 mb-3">
                <h3 className="font-medium text-gray-200 text-sm leading-tight">{c.label}</h3>
                <span className="text-2xl font-bold text-gray-300 shrink-0">{c.size}</span>
              </div>
              {c.failure_type && (
                <span
                  className={`inline-block text-xs px-2 py-0.5 rounded mb-2 ${FAILURE_BADGES[c.failure_type] ?? "bg-gray-800 text-gray-400"}`}
                >
                  {c.failure_type}
                </span>
              )}
              <p className="text-xs text-gray-400 line-clamp-3">{c.summary}</p>
              <p className="text-xs text-gray-600 mt-3">{c.created_at?.slice(0, 10)}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
