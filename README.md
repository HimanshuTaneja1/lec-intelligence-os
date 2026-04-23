# LEC Intelligence OS – AI-Powered Trade Intelligence Platform

[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-green.svg)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-16.2+-black.svg)](https://nextjs.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A sophisticated **AI-powered intelligence platform** designed for **UK-China trade analysis** and operations. Combines large language models, specialized tools, and real-time data to provide actionable trade insights.

> **Assignment 2 reviewers — start here:** submission artefacts live at [`SUBMISSION.md`](SUBMISSION.md) (full write-up + hard-mode signals), [`REPORT.md`](REPORT.md) (2-page written report), [`ARCHITECTURE.md`](ARCHITECTURE.md) (architecture + rejected alternatives), [`NEXT.md`](NEXT.md) (one-week roadmap), and [`AI_USAGE.md`](AI_USAGE.md) (honest AI-usage note). Setup: [`SETUP.md`](SETUP.md). Run the graded eval with `python eval/run_eval.py`.

## 🎯 Features

### 🤖 AI Agent Capabilities
- **ReAct Loop Architecture**: Reasoning → Action → Tool Execution → Synthesis
- **Multi-Tool Integration**: Web search, Python REPL, knowledge base, document QA, calendar sync, Wikipedia
- **Parallel Execution**: Concurrent tool execution for faster responses
- **Intelligent Fallback**: Automatic tool fallback on failure
- **Cost Tracking**: Real-time LLM token and cost monitoring
- **Budget Management**: Configurable spending limits with enforcement
- **Memory Management**: Persistent conversation history with configurable retention

### 📊 Trade Intelligence
- **Real-time Market Data**: Live news, forex rates, tariff information
- **Calculation Engine**: Compound interest, percentage calculations, financial modeling
- **Knowledge Base**: Curated UK-China trade regulations and insights
- **Document Analysis**: PDF and document question-answering

### 🔐 Security & Authentication
- **JWT Authentication**: Secure token-based API access
- **Role-based Access Control**: User authentication framework
- **Environment Isolation**: Dev/Prod configuration separation

### 🎨 User Experience
- **Modern Web Interface**: Next.js + React + Tailwind CSS
- **Live Streaming**: Real-time token streaming for responsive UX
- **Tool Execution Tracking**: Visual pipeline of agent actions
- **Conversation History**: Session-based chat persistence
- **Dark Mode Support**: Professional dark theme

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.11+**
- **Node.js 20+**
- **npm or yarn**
- **OpenAI API Key** ([Get one here](https://platform.openai.com/api-keys))
- **Tavily API Key** (for web search) ([Get one here](https://tavily.com/))

### Installation

#### 1. Clone & Setup Backend
```bash
git clone <repository-url>
cd lec-intelligence-os

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

#### 2. Configure Environment
```bash
# Copy example environment file
cp .env.example .env

# Edit .env with your API keys and preferences
nano .env
```

#### 3. Setup Frontend
```bash
cd frontend
npm install
cp .env.example .env.local
```

#### 4. Start Services

**Terminal 1 - Backend:**
```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

**Terminal 2 - Frontend:**
```bash
cd frontend
npm run dev
```

**Access Application:**
- 🌐 Frontend: http://localhost:3000
- 📡 Backend API: http://localhost:8000
- 📚 API Docs: http://localhost:8000/docs

**Default Credentials:**
- Username: `admin`
- Password: `lec2024`

---

## 🏗️ Project Architecture

### Backend Stack
- **Framework**: FastAPI (async, high-performance)
- **LLM Integration**: OpenAI GPT-4o (main), GPT-4o-mini (fast)
- **Agent Pattern**: ReAct loop with parallel tool execution
- **State Management**: In-memory conversation state
- **Authentication**: JWT tokens

### Frontend Stack
- **Framework**: Next.js 16 (React 19)
- **Styling**: Tailwind CSS 4
- **Data Fetching**: Axios + custom hooks
- **Real-time Updates**: Server-sent events (SSE)
- **State**: React hooks + local storage

### Key Components

#### Backend (`/api`)
```
api/
├── main.py              # FastAPI app initialization
├── dependencies.py      # JWT authentication
├── routers/
│   ├── agent.py        # Chat endpoints
│   ├── auth.py         # Login/token endpoints
│   └── health.py       # Health checks
```

#### Agent Engine (`/agent`)
```
agent/
├── runner.py           # Main ReAct loop executor
├── planner.py          # Tool planning & orchestration
├── state.py            # Agent state management
├── memory.py           # Conversation memory
├── cost_tracker.py     # LLM cost monitoring
└── nodes/              # ReAct pipeline stages
    ├── intake.py       # Input processing
    ├── planner.py      # Planning stage
    ├── executor.py     # Tool execution
    ├── observer.py     # Result observation
    └── synthesiser.py  # Final response generation
```

#### Tools (`/tools`)
```
tools/
├── web_search.py       # Real-time web search (Tavily)
├── python_repl.py      # Safe Python execution
├── knowledge_base.py   # Semantic search in KB
├── document_qa.py      # Document question-answering
├── calendar_email.py   # Calendar/email integration
└── wikipedia.py        # Wikipedia lookup
```

#### Frontend (`/frontend`)
```
frontend/
├── app/
│   ├── page.tsx        # Login page
│   └── chat/
│       ├── page.tsx    # Chat interface
│       └── components/ # Chat UI components
├── lib/
│   ├── api.ts         # API client
│   ├── useStream.ts   # SSE streaming hook
│   └── useVoice.ts    # Voice input integration
```

---

## 📖 API Documentation

### Authentication

**Login Endpoint**
```http
POST /auth/login
Content-Type: application/json

{
  "username": "admin",
  "password": "lec2024"
}
```

**Response:**
```json
{
  "access_token": "eyJhbGc...",
  "token_type": "bearer",
  "expires_in": 3600
}
```

### Chat Endpoints

**Non-streaming Chat**
```http
POST /agent/chat
Authorization: Bearer <token>
Content-Type: application/json

{
  "message": "What are the latest UK-China trade developments?",
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "stream": false
}
```

**Response:**
```json
{
  "reply": "Based on recent reports, UK-China trade relations...",
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "plan": "web_search → synthesise",
  "steps": [
    {
      "step_id": 1,
      "tool": "web_search",
      "input": "UK China trade 2026",
      "result": {
        "status": "success",
        "output": "...",
        "latency_ms": 1243
      }
    }
  ],
  "latency_ms": 5123.45,
  "cost": {
    "prompt_tokens": 125,
    "completion_tokens": 245,
    "total_tokens": 370,
    "total_cost_usd": 0.00148,
    "budget_usd": 100.00,
    "budget_remaining": 99.99
  }
}
```

**Streaming Chat (Server-Sent Events)**
```http
POST /agent/chat
Authorization: Bearer <token>
Content-Type: application/json

{
  "message": "Calculate 15% of £500,000",
  "stream": true
}
```

**Stream Events:**
```
data: {"type": "plan", "tools": ["python_repl"], "session_id": "..."}
data: {"type": "tool_start", "tool": "python_repl", "input": "..."}
data: {"type": "tool_done", "tool": "python_repl", "status": "success", "latency_ms": 234}
data: {"type": "synthesising"}
data: {"type": "token", "content": "The result "}
data: {"type": "token", "content": "is £75,000"}
data: {"type": "done", "plan": "python_repl → synthesise", "steps": [...], "latency_ms": 1234, "cost": {...}, "session_id": "..."}
```

### History Management

**Get Conversation History**
```http
GET /agent/history/{session_id}
Authorization: Bearer <token>
```

**Clear Conversation**
```http
DELETE /agent/history/{session_id}
Authorization: Bearer <token>
```

### Health Check
```http
GET /health
GET /health/ready
```

---

## 🐳 Docker Deployment

### Build & Run with Docker Compose
```bash
docker-compose up --build
```

**Services:**
- Backend API: http://localhost:8000
- Frontend: http://localhost:3000

### Environment Variables for Docker
Create `.env` file in root:
```bash
OPENAI_API_KEY=sk-...
TAVILY_API_KEY=tvly-...
MODEL_MAIN=gpt-4o
JWT_SECRET=your-secret-key-here
PORT=8000
```

---

## 🔧 Configuration

### Backend Configuration (`.env`)
```bash
# OpenAI API
OPENAI_API_KEY=sk-...
MODEL_MAIN=gpt-4o              # Primary model
MODEL_FAST=gpt-4-mini           # Fast model for simple tasks

# Web Search
TAVILY_API_KEY=tvly-...

# JWT
JWT_SECRET=change-in-production

# Agent Behavior
MAX_STEPS=6                     # Max tool calls per query
MAX_HISTORY_TURNS=20            # Conversation memory size
BUDGET_USD=0.10                 # Per-query hard spending cap (USD)

# Logging
LOG_LEVEL=INFO
```

### Frontend Configuration (`.env.local` / `.env.production`)
```bash
# Development
NEXT_PUBLIC_API_URL=http://localhost:8000

# Production
NEXT_PUBLIC_API_URL=https://api.example.com
```

---

## 🧪 Testing

### Run Backend Tests
```bash
pytest tests/ -v --cov=agent --cov=api
```

### Run Frontend Tests
```bash
cd frontend
npm test
```

---

## 📈 Performance Considerations

- **Parallel Tool Execution**: Multiple tools run concurrently when independent
- **Smart Caching**: Conversation memory cached in-process
- **Streaming Responses**: Real-time token streaming prevents timeout
- **Cost Optimization**: Dual-model strategy (fast + powerful)
- **Fallback Mechanisms**: Automatic retry with fallback tools
- **Request Batching**: SSE reduces overhead vs polling

---

## 🔒 Security Best Practices

✅ **Implemented:**
- JWT token-based authentication
- CORS configuration with specific allowed origins
- Environment variable isolation (no hardcoded secrets)
- Input validation on all endpoints
- Error handling without sensitive data leaks
- HTTPS ready (configure in reverse proxy)

⚠️ **Recommendations for Production:**
- Use HTTPS/TLS for all communications
- Rotate JWT secret keys regularly
- Implement rate limiting
- Add request logging and monitoring
- Use environment-specific secrets management
- Implement API key rotation
- Add request timeout limits
- Use database for session storage (not in-memory)

---

## 🚦 Status Indicators

| Component | Health Check |
|-----------|---|
| Backend API | GET `/health` → `200 OK` |
| LLM Connection | Automatic in first chat request |
| Web Search | Tested on first search query |
| Database | In-memory (ephemeral) |

---

## 📝 Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development guidelines.

### Code Style
```bash
# Format code
black .
isort .

# Lint
flake8 .

# Type checking
mypy agent/ api/
```

---

## 📄 License

This project is licensed under the MIT License - see [LICENSE](LICENSE) file for details.

---

## 🤝 Support & Documentation

- **API Documentation**: http://localhost:8000/docs (Swagger UI)
- **Architecture Guide**: See [ARCHITECTURE.md](ARCHITECTURE.md)
- **Deployment Guide**: See [DEPLOYMENT.md](DEPLOYMENT.md)
- **Setup Instructions**: See [SETUP.md](SETUP.md)

---

## 🎓 Project Summary

**LEC Intelligence OS** is a production-ready AI agent platform combining:
- ✅ Enterprise-grade architecture (ReAct pattern)
- ✅ Real-time tool integration
- ✅ Cost monitoring & budgeting
- ✅ Modern async/await Python stack
- ✅ Professional React frontend
- ✅ Comprehensive API documentation
- ✅ Docker deployment ready
- ✅ Security-first design

Perfect for **specialized domain intelligence** applications requiring sophisticated reasoning and real-time data integration.

---

**Built with ❤️ for LEC Global Operations**
