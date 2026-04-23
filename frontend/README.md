# Frontend (Next.js)

This is the web UI for **LEC Intelligence OS**.

## Local dev

From this `frontend/` directory:

```bash
npm install
npm run dev
```

The backend API base URL is configured via:

- `NEXT_PUBLIC_API_URL` (defaults to `http://localhost:8000`)

Example `.env.local`:

```bash
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

