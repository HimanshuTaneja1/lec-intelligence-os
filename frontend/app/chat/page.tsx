"use client";
import { useState, useCallback, useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import { Send, Mic, MicOff, Download, Moon, Sun } from "lucide-react";
import { v4 as uuidv4 } from "uuid";
import ChatWindow, { Message } from "./components/ChatWindow";
import SessionList, { SessionMeta } from "./components/SessionList";
import LiveToolFeed, { LiveStep } from "./components/LiveToolFeed";
import { clearHistory, getToken } from "@/lib/api";
import { streamChat, StreamEvent } from "@/lib/useStream";
import { useVoice } from "@/lib/useVoice";
import { exportChatAsPdf } from "@/lib/exportPdf";

type Phase = "idle" | "planning" | "running" | "synthesising" | "done";

export default function ChatPage() {
  const router = useRouter();
  const [input, setInput]         = useState("");
  const [loading, setLoading]     = useState(false);
  const [dark, setDark]           = useState(false);
  const [sessionId, setSessionId] = useState(() => uuidv4());
  const [messages, setMessages]   = useState<Message[]>([]);
  const [sessions, setSessions]   = useState<SessionMeta[]>([]);

  // Live feed state
  const [phase, setPhase]           = useState<Phase>("idle");
  const [liveTools, setLiveTools]   = useState<string[]>([]);
  const [liveSteps, setLiveSteps]   = useState<LiveStep[]>([]);
  const [streamText, setStreamText] = useState("");
  const streamTextRef               = useRef("");

  useEffect(() => {
    const id = uuidv4();
    setSessionId(id);
    setSessions([{ id, preview: "New chat", timestamp: new Date() }]);
  }, []);

  useEffect(() => {
    if (dark) document.documentElement.classList.add("dark");
    else document.documentElement.classList.remove("dark");
  }, [dark]);

  // Keep ref in sync with streamText for use inside callbacks
  useEffect(() => { streamTextRef.current = streamText; }, [streamText]);

  // Stream tokens into the last assistant message live
  useEffect(() => {
    if (!streamText) return;
    setMessages((p) => {
      if (p.length === 0) return p;
      const last = p[p.length - 1];
      if (last.role !== "assistant") return p;
      return [...p.slice(0, -1), { ...last, content: streamText }];
    });
  }, [streamText]);

  const handleSend = useCallback(async (overrideText?: string) => {
    const text = (overrideText ?? input).trim();
    if (!text || loading) return;
    if (!getToken()) { router.push("/"); return; }

    // Reset live feed
    setLiveTools([]);
    setLiveSteps([]);
    setStreamText("");
    streamTextRef.current = "";
    setPhase("planning");
    setLoading(true);

    // Add user message
    setMessages((p) => [...p, { id: uuidv4(), role: "user", content: text }]);
    setInput("");

    // Add empty assistant placeholder for streaming into
    const assistantId = uuidv4();
    setMessages((p) => [...p, { id: assistantId, role: "assistant", content: "" }]);

    setSessions((p) =>
      p.map((s) => s.id === sessionId ? { ...s, preview: text.slice(0, 40) } : s)
    );

    try {
      await streamChat(text, sessionId, (event: StreamEvent) => {
        switch (event.type) {

          case "plan":
            setLiveTools(event.tools);
            setPhase("running");
            break;

          case "tool_start":
            setLiveSteps((p) => [...p, {
              tool:   event.tool,
              status: "running",
              input:  event.input,
            }]);
            break;

          case "tool_done":
            setLiveSteps((p) => p.map((s) =>
              s.tool === event.tool && s.status === "running"
                ? { ...s, status: event.status === "success" ? "success" : "error", latency_ms: event.latency_ms }
                : s
            ));
            break;

          case "synthesising":
            setPhase("synthesising");
            break;

          case "token":
            setStreamText((p) => p + event.content);
            break;

          case "done":
            setPhase("done");
            // Attach meta to the last assistant message
            setMessages((p) => {
              if (p.length === 0) return p;
              const last = p[p.length - 1];
              if (last.role !== "assistant") return p;
              return [
                ...p.slice(0, -1),
                {
                  ...last,
                  content: streamTextRef.current || last.content,
                  meta: {
                    reply:      streamTextRef.current,
                    session_id: event.session_id,
                    plan:       event.plan,
                    steps:      event.steps as never,
                    latency_ms: event.latency_ms,
                    cost:       event.cost as never,
                  },
                },
              ];
            });
            setTimeout(() => setPhase("idle"), 1500);
            break;

          case "error":
            setMessages((p) => {
              if (p.length === 0) return p;
              const last = p[p.length - 1];
              if (last.role !== "assistant") return p;
              return [...p.slice(0, -1), { ...last, content: `⚠️ ${event.message}` }];
            });
            break;
        }
      });
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Request failed";
      setMessages((p) => {
        if (p.length === 0) return p;
        const last = p[p.length - 1];
        if (last.role !== "assistant") return p;
        return [...p.slice(0, -1), { ...last, content: `⚠️ Error: ${msg}` }];
      });
    } finally {
      setLoading(false);
    }
  }, [input, loading, sessionId, router]);

  const { listening, startListening, stopListening } = useVoice((transcript) => {
    setInput(transcript);
    handleSend(transcript);
  });

  const handleNew = () => {
    const id = uuidv4();
    setSessionId(id);
    setMessages([]);
    setPhase("idle");
    setLiveTools([]);
    setLiveSteps([]);
    setStreamText("");
    setSessions((p) => [{ id, preview: "New chat", timestamp: new Date() }, ...p]);
  };

  const handleSelect = (id: string) => {
    setSessionId(id);
    setMessages([]);
    setPhase("idle");
  };

  const handleClear = async (id: string) => {
    try { await clearHistory(id); } catch {}
    setSessions((p) => p.filter((s) => s.id !== id));
    if (id === sessionId) handleNew();
  };

  return (
    <div className={`flex h-screen ${dark ? "dark bg-gray-950" : "bg-gray-50"}`}>
      <SessionList
        sessions={sessions} activeId={sessionId}
        onSelect={handleSelect} onNew={handleNew} onClear={handleClear}
      />

      <div className="flex-1 flex flex-col min-w-0">
        {/* Header */}
        <div className={`border-b px-6 py-3 flex items-center justify-between flex-shrink-0 ${
          dark ? "bg-gray-900 border-gray-700" : "bg-white border-gray-200"
        }`}>
          <div>
            <h1 className={`font-bold ${dark ? "text-white" : "text-gray-800"}`}>
              LEC Intelligence OS
            </h1>
            <p className="text-xs text-gray-400">
              UK-China Trade · Robotics · AI Regulation · Market Intelligence
            </p>
          </div>
          <div className="flex items-center gap-2">
            {messages.filter(m => m.role === "assistant" && m.content).length > 0 && (
              <button
                onClick={() => exportChatAsPdf(messages, sessionId)}
                className="flex items-center gap-1 text-xs px-3 py-1.5 rounded-lg bg-green-50 text-green-700 hover:bg-green-100 transition border border-green-200"
              >
                <Download size={12} /> Export PDF
              </button>
            )}
            <button
              onClick={() => setDark(!dark)}
              className={`p-2 rounded-lg transition ${dark ? "text-yellow-400 hover:bg-gray-800" : "text-gray-400 hover:bg-gray-100"}`}
            >
              {dark ? <Sun size={16} /> : <Moon size={16} />}
            </button>
            <button
              onClick={() => router.push("/")}
              className="text-xs text-gray-400 hover:text-red-500 transition px-3 py-1 rounded-lg hover:bg-red-50"
            >
              Logout
            </button>
          </div>
        </div>

        {/* Messages */}
        <ChatWindow
          messages={messages}
          loading={false}
          dark={dark}
          onSuggestion={handleSend}
        />

        {/* Live tool feed — visible while agent is working */}
        {phase !== "idle" && (
          <div className={`px-6 pb-2 flex-shrink-0 ${dark ? "bg-gray-950" : "bg-gray-50"}`}>
            <LiveToolFeed
              tools={liveTools}
              steps={liveSteps}
              phase={phase}
              dark={dark}
            />
          </div>
        )}

        {/* Input bar */}
        <div className={`border-t px-4 py-3 flex-shrink-0 ${
          dark ? "bg-gray-900 border-gray-700" : "bg-white border-gray-200"
        }`}>
          <div className="flex gap-2 items-end max-w-4xl mx-auto">
            <textarea
              rows={2}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  handleSend();
                }
              }}
              placeholder={
                listening
                  ? "🎤 Listening... speak now"
                  : "Ask about UK-China trade, calculate tariffs, get live market data..."
              }
              className={`flex-1 resize-none rounded-xl border px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 transition ${
                listening
                  ? "border-red-400 bg-red-50"
                  : dark
                  ? "bg-gray-800 border-gray-600 text-white placeholder-gray-400"
                  : "bg-gray-50 border-gray-200"
              }`}
            />
            <button
              onClick={listening ? stopListening : startListening}
              className={`rounded-xl px-4 py-3 transition flex-shrink-0 ${
                listening
                  ? "bg-red-500 hover:bg-red-600 text-white animate-pulse"
                  : dark
                  ? "bg-gray-700 hover:bg-gray-600 text-gray-300"
                  : "bg-gray-100 hover:bg-gray-200 text-gray-600"
              }`}
              title={listening ? "Stop listening" : "Voice input"}
            >
              {listening ? <MicOff size={16} /> : <Mic size={16} />}
            </button>
            <button
              onClick={() => handleSend()}
              disabled={loading || !input.trim()}
              className="bg-blue-600 hover:bg-blue-700 disabled:opacity-40 text-white rounded-xl px-4 py-3 transition flex-shrink-0"
            >
              <Send size={16} />
            </button>
          </div>
          <p className={`text-xs mt-1 text-center ${dark ? "text-gray-600" : "text-gray-300"}`}>
            Enter to send · Shift+Enter for new line · 🎤 Click mic to speak
          </p>
        </div>
      </div>
    </div>
  );
}