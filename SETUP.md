# Setup (Local Development)

## Prerequisites

- Python 3.11+
- Node.js 20+

## Backend (FastAPI)

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

copy .env.example .env
```

Set your keys in `.env` (do **not** commit it):

- `OPENAI_API_KEY`
- `TAVILY_API_KEY`

Run the API:

```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

API docs: `http://localhost:8000/docs`

## Frontend (Next.js)

```bash
cd frontend
npm install
copy .env.production .env.local
```

Run the web app:

```bash
npm run dev
```

UI: `http://localhost:3000`

