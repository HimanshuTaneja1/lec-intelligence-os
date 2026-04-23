# ARCHITECTURE.md - LEC Intelligence OS Technical Architecture

## System Overview

LEC Intelligence OS is built on the **ReAct (Reasoning + Acting)** pattern - a proven architecture for AI agents that combine language model reasoning with external tool execution.

```
┌─────────────────────────────────────────────────────────────┐
│                    Frontend (Next.js)                        │
│  - React 19 UI with Tailwind CSS                             │
│  - Real-time SSE streaming                                   │
│  - JWT authentication                                        │
└────────────────────┬────────────────────────────────────────┘
                     │ HTTPS/HTTP
                     │
┌────────────────────┴────────────────────────────────────────┐
│                   FastAPI Backend                            │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  Router Layer (api/routers/)                         │   │
│  │  - /auth/login        → JWT token generation         │   │
│  │  - /agent/chat        → Chat endpoint (streaming)    │   │
│  │  - /agent/history/*   → Conversation management      │   │
│  │  - /health/*          → Health checks                │   │
│  └──────────────────────────────────────────────────────┘   │
│                        │                                     │
│  ┌──────────────────────┴──────────────────────────────┐    │
│  │          Agent Execution Engine (agent/)            │    │
│  │                                                      │    │
│  │  1. INTAKE → Parse & validate user query            │    │
│  │  2. PLAN → Generate tool execution strategy          │    │
│  │  3. EXECUTE → Run tools in parallel                  │    │
│  │  4. OBSERVE → Process tool results                   │    │
│  │  5. SYNTHESIZE → Generate LLM response               │    │
│  │                                                      │    │
│  └──────────────────────┬───────────────────────────────┘   │
│                         │                                    │
│  ┌──────────────────────┴───────────────────────────────┐   │
│  │         Tool Execution Layer (tools/)                │   │
│  │                                                      │   │
│  │  ├─ WebSearchTool → Tavily API                       │   │
│  │  ├─ PythonREPLTool → Safe code execution             │   │
│  │  ├─ KnowledgeBaseTool → Semantic search (FAISS)      │   │
│  │  ├─ DocumentQATool → Document question answering     │   │
│  │  ├─ CalendarEmailTool → Calendar/email integration   │   │
│  │  └─ WikipediaLookupTool → Wikipedia API              │   │
│  │                                                      │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │      Supporting Services (agent/)                    │   │
│  │  - Memory Management → Conversation persistence      │   │
│  │  - Cost Tracking → Token & USD cost monitoring       │   │
│  │  - Budget Enforcement → Spending limits              │   │
│  │  - Planning → Tool orchestration strategy            │   │
│  └──────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────┘
```

---

## Core Components

### 1. Frontend (Next.js React Application)

**Purpose**: User-facing interface for intelligent chat and interaction

**Key Files**:
- `app/page.tsx` - Login authentication page
- `app/chat/page.tsx` - Main chat interface with streaming
- `lib/api.ts` - Axios HTTP client with JWT authentication
- `lib/useStream.ts` - Server-sent events (SSE) streaming hook
- `lib/useVoice.ts` - Voice input integration

**Features**:
- ✅ JWT token management
- ✅ Real-time SSE streaming from backend
- ✅ Live tool execution visualization
- ✅ Conversation history & session management
- ✅ Cost/latency display
- ✅ Dark mode support
- ✅ Responsive design (mobile-friendly)

**Data Flow**:
```
User Input → Axios POST /agent/chat → SSE Stream → React State → UI Update
```

---

### 2. API Layer (FastAPI)

**Purpose**: HTTP REST API with authentication and request routing

**Key Files**:
- `api/main.py` - FastAPI app initialization, CORS middleware
- `api/dependencies.py` - JWT token validation
- `api/routers/auth.py` - Login/token generation
- `api/routers/agent.py` - Chat & history endpoints
- `api/routers/health.py` - Health check endpoints

**Authentication Flow**:
```
POST /auth/login (username, password)
↓
Generate JWT token with RS256
↓
Client stores token in localStorage
↓
All subsequent requests: Authorization: Bearer <token>
↓
Middleware validates token via get_current_user()
```

**Streaming Implementation**:
- Uses FastAPI `StreamingResponse`
- Server-sent events (text/event-stream)
- Real-time tool progress updates
- Token-by-token LLM streaming

---

### 3. Agent Execution Engine

**Architecture**: ReAct Loop (Reasoning → Acting → Synthesis)

**Process**:

#### Phase 1: Planning
```python
# File: agent/runner.py -> _make_plan()

Keyword Matching (fast path):
- "news" keywords → web_search tool
- "calculate" keywords → python_repl tool

OR

LLM-based Planning:
- Analyze user query
- Select appropriate tools
- Determine execution order
- Identify dependencies
```

#### Phase 2: Execution
```python
# File: agent/runner.py -> _execute_plan()

Parallel Execution:
- Independent tools run concurrently
- Dependent tools wait for prerequisites
- Automatic retry with fallback on failure
- Budget checking after each step
```

#### Phase 3: Synthesis
```python
# File: agent/runner.py -> _synthesise()

1. Compile tool results into context
2. Stream tokens from LLM
3. Save conversation to memory
4. Calculate final costs & latency
```

**State Management**:
```python
# File: agent/state.py

AgentState {
    session_id: str              # Unique session identifier
    query: str                   # Original user query
    plan_summary: str            # Execution plan
    tool_results: List[StepRecord] # Tool outputs
    budget_exceeded: bool        # Cost limit status
}
```

---

### 4. Tool Layer

Each tool implements the base `Tool` interface:

```python
# File: tools/base.py

class Tool(ABC):
    @abstractmethod
    async def run(self, query: str, step_id: int) -> ToolResult:
        """Execute tool and return result"""
        pass
```

**Available Tools**:

| Tool | Purpose | Provider | Fallback |
|------|---------|----------|----------|
| `WebSearchTool` | Real-time web search | Tavily API | Wikipedia |
| `PythonREPLTool` | Code execution | RestrictedPython | N/A |
| `KnowledgeBaseTool` | Semantic search | FAISS | WebSearch |
| `DocumentQATool` | Document Q&A | LangChain | N/A |
| `CalendarEmailTool` | Calendar/email | iCalendar | N/A |
| `WikipediaLookupTool` | Encyclopedia | Wikipedia API | N/A |

**Fallback Strategy**:
```python
_FALLBACK = {
    "web_search": "wikipedia",
    "knowledge_base": "web_search"
}

# If primary tool fails 2x, use fallback
```

---

### 5. Memory Management

**Conversation Memory**:
```python
# File: agent/memory.py

ConversationMemory {
    sessions: Dict[str, List[Message]]
    MAX_HISTORY_TURNS: int  # Configurable retention
}

# Storage: In-memory (can be extended to Redis/DB)
```

**Session Persistence**:
- Unique UUID per conversation
- Last N turns retained (default: 20)
- Cleared on timeout or explicit delete
- Used for context in subsequent queries

---

### 6. Cost Tracking & Budget Enforcement

**Purpose**: Monitor LLM API costs and enforce spending limits

```python
# File: agent/cost_tracker.py

CostTracker {
    prompt_tokens: int
    completion_tokens: int
    total_cost_usd: float
    budget_limit: float
    
    # Methods:
    - track_tokens(usage)  # Record LLM usage
    - check_budget()       # Raise error if exceeded
    - summary()            # Return cost breakdown
}
```

**Cost Calculation**:
```
OpenAI Pricing (GPT-4o):
- Input: $2.50 per 1M tokens
- Output: $10.00 per 1M tokens

Example:
100 prompt tokens + 200 completion tokens
= (100 * 0.0000025) + (200 * 0.000010)
= $0.000250 + $0.002000
= $0.00225 per request
```

---

## Data Flow Examples

### Example 1: Simple Query
```
User: "What is 15% of £500,000?"

1. INTAKE
   - Parse: calculation request
   
2. PLAN (Keyword Match)
   - Identify: "percentage" keyword
   - Tool: python_repl
   
3. EXECUTE
   - Run: python_repl("What is 15% of £500,000?")
   - Result: £75,000
   
4. SYNTHESIZE
   - Generate: "15% of £500,000 is £75,000"
   - Stream tokens to frontend
   
Time: ~500ms | Cost: ~$0.0001
```

### Example 2: Complex Query
```
User: "What are latest UK-China trade tariffs and can you calculate the impact on a £1M shipment?"

1. PLAN
   - web_search: "UK China tariffs 2026"
   - python_repl: "Calculate tariff impact"
   
2. EXECUTE (Parallel)
   - Tool 1: web_search → tariff rates
   - Tool 2: python_repl → calculation
   
3. SYNTHESIZE
   - Combine results into coherent response
   - Stream response tokens
   
Time: ~3-4s | Cost: ~$0.01
```

---

## Error Handling

**Retry Strategy**:
```python
# File: agent/runner.py -> _run_with_retry()

MAX_RETRY = 2

For each tool execution:
  - Try 1 (no wait)
  - Try 2 (0.5s wait)
  - Fallback tool
  
If all fail: Return error result with details
```

**Validation**:
- Input message: non-empty string required
- Token limits: Enforce MAX_STEPS (default: 6)
- Budget: Check after each tool execution
- Session ID: UUID format validation

---

## Performance Optimizations

### 1. Parallel Execution
```python
# Run independent tools concurrently
results = await asyncio.gather(
    *[_run_with_retry(tool) for tool in independent_tools],
    return_exceptions=False
)
```

### 2. Streaming Responses
```python
# Stream LLM tokens real-time (don't wait for full response)
async for chunk in stream_response:
    yield {"type": "token", "content": chunk.delta.content}
```

### 3. Caching
- Conversation memory cached in-memory
- Tool results reused within session
- No database I/O during request

### 4. Dual-Model Strategy
```python
MODEL_MAIN = "gpt-4o"        # Complex reasoning
MODEL_FAST = "gpt-4o-mini"   # Simple tasks
```

---

## Security Architecture

### Authentication
```python
# JWT Token Structure
{
  "sub": "username",           # Subject
  "exp": 1234567890,          # Expiration
  "iat": 1234567890           # Issued At
}
# Signed with HS256 (symmetric)
```

### Authorization
```python
# Every endpoint requires valid JWT
@router.get("/protected")
async def protected_route(user: dict = Depends(get_current_user)):
    # user = {"username": "...", "payload": {...}}
```

### Input Validation
```python
# Pydantic models validate all inputs
class ChatRequest(BaseModel):
    message: str              # Required, non-empty
    session_id: Optional[str] # UUID format
    stream: bool = False      # Default false
```

---

## Deployment Architecture

### Development
```
localhost:3000 ←→ localhost:8000
(Next.js Dev)    (Uvicorn Reload)
```

### Production (Docker)
```
Frontend Container     Backend Container
(Next.js)            (Uvicorn)
:3000  ←────────→  :8000
        (network)
```

### Scaling Considerations
- Stateless API (can run multiple instances)
- Move memory to Redis for multi-instance
- Use database instead of in-memory sessions
- Add request queuing with Celery/RQ
- Implement caching layer (Redis)
- Use load balancer (Nginx/HAProxy)

---

## Technology Decisions

| Layer | Choice | Rationale |
|-------|--------|-----------|
| Language | Python 3.11+ | Async support, ML ecosystem |
| Framework | FastAPI | High performance, auto-docs, async |
| Frontend | Next.js | SSR, TypeScript, production-ready |
| Auth | JWT | Stateless, scalable, standard |
| Tool Orchestration | ReAct | Proven for agent reasoning |
| Streaming | SSE | Simpler than WebSocket, HTTP-native |
| Memory | In-memory Dict | Fast, suitable for stateless design |
| Cost Tracking | OpenAI usage | Direct from API, accurate billing |

---

## Testing Strategy

### Backend
```bash
# Unit tests for individual components
pytest tests/unit/ -v

# Integration tests for API
pytest tests/integration/ -v

# Coverage
pytest --cov=agent --cov=api
```

### Frontend
```bash
# Component tests
npm run test

# E2E tests
npm run test:e2e
```

---

## Monitoring & Observability

**Implemented**:
- ✅ Structured logging (loguru)
- ✅ Response time tracking (X-Response-Time-Ms header)
- ✅ Cost monitoring (real-time tracking)
- ✅ Error logging with context
- ✅ Session tracking

**Recommended for Production**:
- OpenTelemetry instrumentation
- Prometheus metrics export
- ELK stack for log aggregation
- Jaeger for distributed tracing
- Alert rules for cost/errors/latency

---

**Architecture Version**: 2.0  
**Last Updated**: April 2026  
**Author**: LEC Engineering Team
