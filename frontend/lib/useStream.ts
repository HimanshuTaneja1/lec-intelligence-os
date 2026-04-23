import { getToken } from "./api";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type StreamEvent =
  | { type: "plan";        tools: string[]; session_id: string }
  | { type: "tool_start";  tool: string; input: string }
  | { type: "tool_done";   tool: string; status: string; latency_ms: number; error: string | null }
  | { type: "synthesising" }
  | { type: "token";       content: string }
  | { type: "done";        plan: string; steps: unknown[]; latency_ms: number; cost: unknown; session_id: string }
  | { type: "error";       message: string };

export async function streamChat(
  message: string,
  sessionId: string,
  onEvent: (event: StreamEvent) => void,
): Promise<void> {
  const res = await fetch(`${API_URL}/agent/chat`, {
    method:  "POST",
    headers: {
      "Content-Type":  "application/json",
      "Authorization": `Bearer ${getToken()}`,
    },
    body: JSON.stringify({ message, session_id: sessionId, stream: true }),
  });

  if (!res.ok) throw new Error(`HTTP ${res.status}`);

  const reader  = res.body!.getReader();
  const decoder = new TextDecoder();
  let   buffer  = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";

    for (const line of lines) {
      if (!line.startsWith("data: ")) continue;
      const raw = line.slice(6).trim();
      if (raw === "[DONE]") return;
      try {
        const event = JSON.parse(raw) as StreamEvent;
        onEvent(event);
      } catch {
        // skip malformed chunks
      }
    }
  }
}