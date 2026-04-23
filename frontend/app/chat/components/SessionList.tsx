"use client";
import { Plus, Trash2, MessageSquare } from "lucide-react";

export interface SessionMeta {
  id: string;
  preview: string;
  timestamp: Date;
}

export default function SessionList({ sessions, activeId, onSelect, onNew, onClear }: {
  sessions: SessionMeta[]; activeId: string;
  onSelect: (id: string) => void; onNew: () => void; onClear: (id: string) => void;
}) {
  return (
    <div className="w-60 flex-shrink-0 bg-gray-900 text-white flex flex-col h-full border-r border-gray-800">
      <div className="p-4 border-b border-gray-800">
        <div className="flex items-center gap-3">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src="/lec-logo.svg"
            alt="LEC"
            width={36}
            height={36}
            className="rounded-lg shadow-md ring-1 ring-white/10"
          />
          <div className="leading-tight">
            <p className="font-semibold text-sm tracking-tight">LEC Intelligence</p>
            <p className="text-[11px] text-gray-400">London Export Corp</p>
          </div>
        </div>
      </div>

      <div className="px-3 pt-3">
        <button
          onClick={onNew}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 text-sm font-medium transition shadow-sm"
        >
          <Plus size={14} /> New Chat
        </button>
      </div>

      <div className="flex-1 overflow-y-auto mt-4 px-2 space-y-1">
        <p className="text-[10px] text-gray-500 px-2 mb-1 uppercase tracking-[0.15em]">Sessions</p>
        {sessions.map((s) => (
          <div
            key={s.id}
            className={`group flex items-center justify-between px-3 py-2 rounded-lg cursor-pointer text-sm transition ${
              s.id === activeId
                ? "bg-gray-800 text-white ring-1 ring-violet-500/40"
                : "text-gray-300 hover:bg-gray-800/70"
            }`}
            onClick={() => onSelect(s.id)}
          >
            <div className="flex items-center gap-2 flex-1 min-w-0">
              <MessageSquare size={12} className="flex-shrink-0 text-gray-400" />
              <span className="truncate">{s.preview || "New chat"}</span>
            </div>
            <button
              onClick={(e) => { e.stopPropagation(); onClear(s.id); }}
              className="opacity-0 group-hover:opacity-100 text-gray-500 hover:text-red-400 transition ml-1 flex-shrink-0"
              aria-label="Delete session"
            >
              <Trash2 size={12} />
            </button>
          </div>
        ))}
      </div>

      <div className="p-3 border-t border-gray-800 text-xs text-gray-500 flex items-center gap-2">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/lec-logo.svg" alt="" width={16} height={16} className="rounded-sm opacity-90" />
        <span className="font-medium text-gray-300">admin</span>
      </div>
    </div>
  );
}
