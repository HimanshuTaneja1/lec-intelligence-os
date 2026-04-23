import axios from "axios";

const BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface ChatResponse {
  reply: string;
  session_id: string;
  plan: string;
  steps: Step[];
  latency_ms: number;
  cost: Cost;
}

export interface Step {
  step_id: number;
  tool: string;
  input: string;
  result: {
    status: string;
    output: string | null;
    error: string | null;
    latency_ms: number;
  };
}

export interface Cost {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  total_cost_usd: number;
  budget_usd: number;
  budget_remaining: number;
}

export interface HistoryTurn {
  role: "user" | "assistant";
  content: string;
}

let _token = "";

export function setToken(t: string) {
  _token = t;
}

export function getToken(): string {
  return _token;
}

export async function login(username: string, password: string): Promise<string> {
  const res = await axios.post(`${BASE}/auth/login`, { username, password });
  const token = res.data.access_token;
  setToken(token);
  return token;
}

export async function sendMessage(
  message: string,
  session_id?: string
): Promise<ChatResponse> {
  const res = await axios.post(
    `${BASE}/agent/chat`,
    { message, session_id, stream: false },
    { headers: { Authorization: `Bearer ${_token}` } }
  );
  return res.data;
}

export async function getHistory(session_id: string): Promise<HistoryTurn[]> {
  const res = await axios.get(`${BASE}/agent/history/${session_id}`, {
    headers: { Authorization: `Bearer ${_token}` },
  });
  return res.data;
}

export async function clearHistory(session_id: string): Promise<void> {
  await axios.delete(`${BASE}/agent/history/${session_id}`, {
    headers: { Authorization: `Bearer ${_token}` },
  });
}