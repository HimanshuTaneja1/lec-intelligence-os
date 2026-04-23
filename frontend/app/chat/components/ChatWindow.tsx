"use client";
import { useEffect, useRef } from "react";
import ReactMarkdown from "react-markdown";
import ToolTrace from "./ToolTrace";
import { ChatResponse } from "@/lib/api";

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  meta?: ChatResponse;
}

export default function ChatWindow({ messages, loading, dark, onSuggestion }: {
  messages: Message[]; loading: boolean; dark?: boolean; onSuggestion?: (text: string) => void;
}) {
  const bottomRef = useRef<HTMLDivElement>(null);
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, loading]);

  const suggestions = [
    "Latest UK-China trade news 2026",
    "Calculate 15% tariff on £500,000",
    "UK corporation tax rate 2026",
    "GBP to CNY exchange rate today",
    "Main risks for UK exporters to China",
    "Bank of England base rate 2026",
  ];

  return (
    <div className={`flex-1 overflow-y-auto px-6 py-4 space-y-4 ${dark ? "bg-gray-950" : "bg-gray-50"}`}>
      {messages.length === 0 && (
        <div className="flex flex-col items-center justify-center h-full text-center space-y-4 pt-10">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src="/lec-logo.svg"
            alt="LEC"
            width={72}
            height={72}
            className="rounded-2xl shadow-lg ring-1 ring-black/5"
          />
          <p className={`text-xl font-bold ${dark ? "text-white" : "text-gray-700"}`}>LEC Intelligence OS</p>
          <p className={`text-sm max-w-md ${dark ? "text-gray-400" : "text-gray-400"}`}>
            AI-powered trade intelligence for UK-China operations. Ask anything, calculate tariffs, or get live market data.
          </p>
          <div className="grid grid-cols-2 gap-2 mt-2 text-xs max-w-lg w-full">
            {suggestions.map((q) => (
              <div
                key={q}
                onClick={() => onSuggestion?.(q)}
                className={`rounded-xl px-3 py-2 cursor-pointer border text-left transition ${
                  dark
                    ? "bg-gray-800 border-gray-700 text-gray-300 hover:border-blue-500 hover:bg-gray-700"
                    : "bg-white border-gray-200 text-gray-500 hover:border-blue-400 hover:bg-blue-50"
                }`}
              >
                {q}
              </div>
            ))}
          </div>
        </div>
      )}

      {messages.map((msg) => (
        <div key={msg.id} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
          <div className={`max-w-[78%] rounded-2xl px-4 py-3 shadow-sm ${
            msg.role === "user"
              ? "bg-blue-600 text-white"
              : dark ? "bg-gray-800 border border-gray-700 text-gray-100"
                     : "bg-white border border-gray-100 text-gray-800"
          }`}>
            {msg.role === "assistant" && msg.meta && (
              <ToolTrace plan={msg.meta.plan} steps={msg.meta.steps} cost={msg.meta.cost} latency={msg.meta.latency_ms} dark={dark} />
            )}
            <div className={`prose prose-sm max-w-none ${dark ? "prose-invert" : ""}`}>
              <ReactMarkdown>{msg.content}</ReactMarkdown>
            </div>
          </div>
        </div>
      ))}

      {loading && (
        <div className="flex justify-start">
          <div className={`rounded-2xl px-4 py-3 text-sm flex items-center gap-2 shadow-sm border ${
            dark ? "bg-gray-800 border-gray-700 text-gray-400" : "bg-white border-gray-100 text-gray-400"
          }`}>
            <span className="flex gap-1">
              {[0, 150, 300].map((d) => (
                <span key={d} className="w-2 h-2 bg-blue-400 rounded-full animate-bounce" style={{ animationDelay: `${d}ms` }} />
              ))}
            </span>
            Agent thinking...
          </div>
        </div>
      )}
      <div ref={bottomRef} />
    </div>
  );
}