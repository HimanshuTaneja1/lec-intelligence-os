"use client";
import { useEffect, useRef } from "react";

export interface LiveStep {
  tool:        string;
  status:      "running" | "success" | "error";
  latency_ms?: number;
  input?:      string;
}

const TOOL_COLOURS: Record<string, string> = {
  web_search:     "bg-blue-500",
  python_repl:    "bg-purple-500",
  knowledge_base: "bg-green-500",
  document_qa:    "bg-yellow-500",
  wikipedia:      "bg-gray-500",
  calendar_email: "bg-pink-500",
};

const TOOL_ICONS: Record<string, string> = {
  web_search:     "🌐",
  python_repl:    "🐍",
  knowledge_base: "📚",
  document_qa:    "📄",
  wikipedia:      "🔍",
  calendar_email: "📅",
};

function ToolRow({ step, dark }: { step: LiveStep; dark?: boolean }) {
  const colour = TOOL_COLOURS[step.tool] ?? "bg-gray-500";
  const icon   = TOOL_ICONS[step.tool]   ?? "🔧";

  return (
    <div className={`flex items-center gap-3 px-3 py-2 rounded-xl text-xs transition-all ${
      dark ? "bg-gray-800" : "bg-gray-50 border border-gray-100"
    }`}>
      <div className="relative flex-shrink-0">
        {step.status === "running" ? (
          <span className="flex h-3 w-3">
            <span className={`animate-ping absolute inline-flex h-full w-full rounded-full ${colour} opacity-75`} />
            <span className={`relative inline-flex rounded-full h-3 w-3 ${colour}`} />
          </span>
        ) : (
          <span className={`inline-flex rounded-full h-3 w-3 ${
            step.status === "success" ? "bg-green-500" : "bg-red-500"
          }`} />
        )}
      </div>
      <span className="font-mono font-medium">{icon} {step.tool}</span>
      {step.input && (
        <span className={`flex-1 truncate ${dark ? "text-gray-500" : "text-gray-400"}`}>
          → &quot;{step.input.slice(0, 60)}{step.input.length > 60 ? "…" : ""}&quot;
        </span>
      )}
      <span className={`ml-auto flex-shrink-0 font-mono ${dark ? "text-gray-500" : "text-gray-400"}`}>
        {step.status === "running" ? (
          <span className="animate-pulse">running...</span>
        ) : step.status === "success" ? (
          <span className="text-green-500">✓ {step.latency_ms}ms</span>
        ) : (
          <span className="text-red-500">✗ failed</span>
        )}
      </span>
    </div>
  );
}

export default function LiveToolFeed({ tools, steps, phase, dark }: {
  tools:  string[];
  steps:  LiveStep[];
  phase:  "planning" | "running" | "synthesising" | "done";
  dark?:  boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => { ref.current?.scrollIntoView({ behavior: "smooth" }); }, [steps]);

  if (phase === "done" && steps.length === 0) return null;

  return (
    <div className={`rounded-2xl border p-3 space-y-2 text-xs mb-2 ${
      dark ? "bg-gray-900 border-gray-700" : "bg-white border-gray-200 shadow-sm"
    }`}>
      <div className={`flex items-center gap-2 font-semibold ${dark ? "text-gray-300" : "text-gray-600"}`}>
        {phase === "planning"     && <><span className="animate-spin inline-block">⚙️</span> Planning query...</>}
        {phase === "running"      && <><span>🔧</span> Executing tools...</>}
        {phase === "synthesising" && <><span className="animate-pulse inline-block">💬</span> Synthesising answer...</>}
        {phase === "done"         && <><span>✅</span> Complete</>}
        {tools.length > 0 && (
          <div className="flex gap-1 ml-2">
            {tools.map((t, i) => (
              <span key={i} className={`px-2 py-0.5 rounded-full font-mono text-white text-xs ${TOOL_COLOURS[t] ?? "bg-gray-500"}`}>
                {t}
              </span>
            ))}
          </div>
        )}
      </div>
      <div className="space-y-1.5">
        {steps.map((s, i) => (
          <ToolRow key={i} step={s} dark={dark} />
        ))}
      </div>
      <div ref={ref} />
    </div>
  );
}