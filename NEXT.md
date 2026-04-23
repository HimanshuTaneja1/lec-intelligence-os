# What I'd Ship Next — One-Week Roadmap

Concrete, ordered by impact-per-engineering-hour. Each item names the file(s) that would change and the production pain it removes.

---

## 1. Redis-backed session + budget store *(1–1.5 days)*

**Why it matters.** Today `agent/memory.py` holds conversation history in a process-local dict and `agent/cost_tracker.py` holds the budget in a module-level object. Two consequences: (a) a restart wipes every conversation, (b) the second Uvicorn worker can't see the first worker's spend, so the "hard budget cap" is actually per-worker, not per-user. At 100 concurrent users this is a correctness bug, not a performance nit.

**What ships.** `agent/memory.py` and `cost_tracker.py` grow a pluggable backend (`InMemoryStore` default, `RedisStore` for prod). Keys: `session:{id}:messages`, `budget:{user_id}:spend_usd_today`. A `BUDGET_SCOPE=user|global` env flag decides whether the cap is per-JWT or shared. Tests: `tests/test_budget_enforcement.py` extended to assert the cap survives a simulated worker restart.

## 2. Real retry/backoff policy on OpenAI + Tavily *(0.5 day)*

**Why it matters.** Right now a 429 from OpenAI falls straight through to the agent's error-path fallback (`web_search` → `wikipedia`). That's a feature for search, but for the *planner* LLM call there is no fallback — the whole turn fails. Under load, GPT-4o 429s are common.

**What ships.** Wrap the OpenAI + Tavily clients in `tenacity` with exponential backoff + jitter, capped at 3 attempts and 5 s total. Add a `RETRYABLE_STATUSES = {429, 500, 502, 503, 504}` constant. Surface retry count in the Loguru line so evals can assert on it. This single change should move the ablation's worst-case success rate up by ~5–10 pp based on current logs.

## 3. Per-tool observability dashboard *(1 day)*

**Why it matters.** `SUBMISSION.md` lists eight concurrency bottlenecks. I can only *fix* the ones I can *see*. Today we log to stdout; I want p50/p95 latency per tool, tokens per turn, and budget-rejection rate in one place.

**What ships.** Emit Prometheus metrics from `agent/runner.py` (`lec_tool_latency_seconds{tool}`, `lec_tokens_total{direction}`, `lec_budget_rejections_total`) via `prometheus-fastapi-instrumentator`. A 12-panel Grafana JSON checked into `ops/grafana/lec-dashboard.json`. Docker-compose gains `prometheus` + `grafana` services with a one-command `make observe` target.

## 4. Document ingestion pipeline for `document_qa` *(1 day)*

**Why it matters.** `document_qa` currently reads from a small seeded corpus. A real user wants to drop a PDF of the latest UK-China MoU and ask questions against it. Without this, the tool is a demo, not a product.

**What ships.** A new `POST /api/documents` endpoint (JWT-protected) that accepts PDF/TXT, chunks with `tiktoken`-aware sliding windows (512 tokens, 64 overlap), embeds with `text-embedding-3-small`, and upserts into a **persistent** vector store — `chromadb` on disk for dev, pgvector/Pinecone selectable via `VECTOR_BACKEND`. Frontend: a minimal upload widget on the chat page, collection-scoped per session. Eval: two new queries in `eval/queries.yaml` that require fresh-document retrieval.

## 5. Per-user JWT, proper auth, and rate limiting *(1 day)*

**Why it matters.** The only user is hardcoded `admin / lec2024` in `api/routers/auth.py`. That's fine for a take-home but it means there's no notion of "Alice's budget" vs "Bob's budget", no audit trail, and no way to rate-limit abuse. Assignment-level: fine. Production-level: a blocker.

**What ships.** SQLAlchemy + SQLite (dev) / Postgres (prod) with a `users` table (`id`, `email`, `hashed_password`, `role`, `daily_budget_usd`). `bcrypt` for passwords, `passlib` already in scope. A `slowapi` rate limiter on `/chat` keyed by JWT subject (default 30 req/min). Registration behind an admin-only endpoint; this is not a signup product. Tests cover auth failure modes and rate-limit 429s.

---

## Deliberately *not* shipping this week

- **Fine-tuned planner.** The keyword-plus-LLM hybrid is already >90% correct on the eval suite; a fine-tune is months of data collection for single-digit improvement.
- **Multi-model routing (Claude / GPT / open-weights).** Interesting, but without item #3 (observability) we can't make the routing decision defensibly.
- **Native mobile client.** The Next.js app is already responsive; a React Native wrapper is scope creep until there is a user asking for it.
