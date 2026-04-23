"use client";
import { Step, Cost } from "@/lib/api";

const COLOURS: Record<string, string> = {
  web_search:     "bg-blue-100 text-blue-800",
  python_repl:    "bg-purple-100 text-purple-800",
  knowledge_base: "bg-green-100 text-green-800",
  document_qa:    "bg-yellow-100 text-yellow-800",
  wikipedia:      "bg-gray-100 text-gray-800",
  calendar_email: "bg-pink-100 text-pink-800",
};

const COLOURS_DARK: Record<string, string> = {
  web_search:     "bg-blue-900 text-blue-300",
  python_repl:    "bg-purple-900 text-purple-300",
  knowledge_base: "bg-green-900 text-green-300",
  document_qa:    "bg-yellow-900 text-yellow-300",
  wikipedia:      "bg-gray-700 text-gray-300",
  calendar_email: "bg-pink-900 text-pink-300",
};

export default function ToolTrace({ plan, steps, cost, latency, dark }: {
  plan: string; steps: Step[]; cost: Cost; latency: number; dark?: boolean;
}) {
  if (!plan && (!steps || steps.length === 0)) return null;
  const palette = dark ? COLOURS_DARK : COLOURS;

  return (
    <div className={`mb-2 text-xs space-y-1 border-b pb-2 ${dark ? "border-gray-700" : "border-gray-100"}`}>
      {plan && (
        <div className="flex flex-wrap gap-1 items-center">
          <span className={`font-medium ${dark ? "text-gray-400" : "text-gray-400"}`}>Plan:</span>
          {plan.split(" → ").map((tool, i) => (
            <span key={i} className={`px-2 py-0.5 rounded-full font-mono ${palette[tool] ?? (dark ? "bg-gray-700 text-gray-300" : "bg-gray-100 text-gray-700")}`}>
              {tool}
            </span>
          ))}
        </div>
      )}
      <div className={`flex flex-wrap gap-3 items-center ${dark ? "text-gray-500" : "text-gray-400"}`}>
        {steps && steps.map((s) => (
          <span key={s.step_id} className="flex items-center gap-1">
            <span className={`w-2 h-2 rounded-full ${s.result.status === "success" ? "bg-green-500" : "bg-red-500"}`} />
            <span className="font-mono">{s.tool}</span>
            <span className={dark ? "text-gray-600" : "text-gray-300"}>{s.result.latency_ms?.toFixed(0)}ms</span>
          </span>
        ))}
        {cost?.total_cost_usd > 0 && (
          <span className="ml-auto">
            💰 ${cost.total_cost_usd.toFixed(4)} · ⚡ {latency?.toFixed(0)}ms · 🔤 {cost.total_tokens}
          </span>
        )}
      </div>
    </div>
  );
}