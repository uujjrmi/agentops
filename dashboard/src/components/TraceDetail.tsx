import { useParams, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ChevronLeft } from "lucide-react";
import { api } from "../api/client";

type Step = {
  step_id: string;
  step_type: string;
  input?: string;
  output?: string;
  status: string;
  latency_ms: number;
  prompt_tokens?: number;
  completion_tokens?: number;
  tool_event?: {
    tool_name: string;
    arguments: Record<string, unknown>;
    output: unknown;
    error?: string;
    latency_ms: number;
    status: string;
  };
};

const STATUS_DOT: Record<string, string> = {
  success: "bg-green-400",
  failure: "bg-red-400",
  retry: "bg-yellow-400",
  timeout: "bg-orange-400",
};

export default function TraceDetail() {
  const { traceId } = useParams<{ traceId: string }>();
  const { data: trace, isLoading } = useQuery({
    queryKey: ["trace", traceId],
    queryFn: () => api.getTrace(traceId!),
    enabled: !!traceId,
  });

  if (isLoading) return <div className="p-8 text-gray-500">Loading…</div>;
  if (!trace) return <div className="p-8 text-gray-500">Trace not found</div>;

  const steps: Step[] = (trace.steps as Step[]) ?? [];

  return (
    <div className="p-8 max-w-4xl">
      <Link
        to="/traces"
        className="flex items-center gap-1.5 text-gray-400 hover:text-gray-200 text-sm mb-6"
      >
        <ChevronLeft size={16} /> Back to traces
      </Link>

      <h1 className="text-xl font-bold mb-1 font-mono">{trace.trace_id}</h1>
      <p className="text-gray-400 text-sm mb-6">
        Agent: <span className="text-gray-200">{trace.agent_name}</span> ·{" "}
        v{trace.agent_version} · {trace.started_at}
      </p>

      {/* Meta bar */}
      <div className="flex gap-4 mb-8 flex-wrap">
        <Badge label="Status" value={trace.status} />
        {trace.failure_type && <Badge label="Failure" value={trace.failure_type} />}
        <Badge label="Latency" value={`${trace.total_latency_ms.toFixed(0)}ms`} />
        <Badge label="Tokens" value={trace.total_tokens.toLocaleString()} />
        <Badge label="Cost" value={`$${trace.total_cost_usd.toFixed(5)}`} />
      </div>

      {trace.failure_message && (
        <div className="bg-red-950/40 border border-red-800/50 rounded-lg p-4 mb-6 text-red-300 text-sm">
          {trace.failure_message}
        </div>
      )}

      {/* Steps timeline */}
      <h2 className="text-sm font-medium text-gray-400 uppercase tracking-wider mb-3">
        Execution Steps ({steps.length})
      </h2>
      <div className="space-y-3">
        {steps.map((step, i) => (
          <div key={step.step_id ?? i} className="bg-gray-900 rounded-xl border border-gray-800 p-4">
            <div className="flex items-center gap-2 mb-2">
              <span className={`w-2 h-2 rounded-full shrink-0 ${STATUS_DOT[step.status] ?? "bg-gray-500"}`} />
              <span className="text-xs font-medium text-gray-300 uppercase">{step.step_type}</span>
              {step.tool_event && (
                <span className="text-xs text-indigo-400 font-mono">{step.tool_event.tool_name}</span>
              )}
              <span className="ml-auto text-xs text-gray-500">{step.latency_ms.toFixed(0)}ms</span>
            </div>
            {step.input && (
              <div className="mb-2">
                <p className="text-xs text-gray-500 mb-1">Input</p>
                <pre className="text-xs text-gray-300 bg-gray-800/50 rounded p-2 overflow-auto max-h-32">
                  {step.input}
                </pre>
              </div>
            )}
            {step.output && (
              <div>
                <p className="text-xs text-gray-500 mb-1">Output</p>
                <pre className="text-xs text-gray-300 bg-gray-800/50 rounded p-2 overflow-auto max-h-32">
                  {step.output}
                </pre>
              </div>
            )}
            {step.tool_event?.error && (
              <p className="text-xs text-red-400 mt-2">Error: {step.tool_event.error}</p>
            )}
          </div>
        ))}
        {steps.length === 0 && <p className="text-gray-600 text-sm">No steps recorded.</p>}
      </div>
    </div>
  );
}

function Badge({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-gray-800 rounded-lg px-3 py-2">
      <p className="text-xs text-gray-500">{label}</p>
      <p className="text-sm font-medium text-gray-200">{value}</p>
    </div>
  );
}
