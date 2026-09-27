# TrendPulse

A chat-based Instagram trend intelligence platform for brand managers — ask questions about what's trending and get grounded answers instead of digging through spreadsheets and decks.

## Why I built this
Part of the social trend intelligence work I own at Galleri5 — brand teams needed fast, conversational access to trend data instead of manually parsing exports.

## How it works
Ingests trend data from CSV exports, classifies incoming questions, runs hybrid (keyword + vector) search over the trend corpus, and answers through a GPT-4o-powered chat interface, scoped per workspace.

## Stack
Python (FastAPI) · GPT-4o (OpenAI) · Supabase (Postgres) · Pinecone (vector search) · Next.js frontend

## Status
Active build — the core ingest/search/chat loop (steps 1-7 of the build order) is working: CSV ingest, security layer, query classifier, hybrid search, GPT-4o chat integration, and the chat interface. Workspace auth, usage dashboard, API keys, MCP, billing, and admin pages are next.

See `docs/product.md`, `docs/tech.md`, and `docs/design.md` for the full spec, schema, and design system — those are the source of truth and are kept current as the build progresses.

---

## Dev Setup

### 1. Backend

```bash
cd backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in OPENAI_API_KEY, SUPABASE_DB_URL, PINECONE_API_KEY, etc.
uvicorn app.main:app --reload --port 8000
```

Schema is created automatically on startup (`app/schema.sql`, idempotent) — no separate migration step needed. It's also safe to paste `app/schema.sql` directly into the Supabase SQL editor if you want the tables to exist before first boot.

### 2. Seed a dev workspace

The chat UI calls the backend as a fixed dev workspace/user until Clerk auth + onboarding exist (Phase 2). Once `SUPABASE_DB_URL` is live (and the backend has started once, so the schema exists), seed it via `psql` or the Supabase SQL editor:

```sql
INSERT INTO workspaces (workspace_id, name, company, tier, unlocked_categories) VALUES (
  'dev-workspace', 'Dev Workspace', 'TrendPulse Internal', 'professional',
  ARRAY['Beauty & Personal Care', 'Fashion', 'Food & Nutrition', 'Entertainment & Lifestyle']
);
INSERT INTO users (user_id, email, workspace_id, role) VALUES (
  'dev-user', 'dev@trendpulse.local', 'dev-workspace', 'owner'
);
```

### 3. Ingest this week's trend data

```bash
curl -X POST http://localhost:8000/api/admin/upload/submit \
  -F "file=@../galleri5-trends-export-04092026-UPDATED.csv" \
  -F "uploaded_by=admin@trendpulse.local"
```

### 4. Frontend

```bash
cd frontend
npm install
cp .env.local.example .env.local   # defaults to http://localhost:8000
npm run dev
```

Open http://localhost:3000 — it redirects straight to `/chat`.

## Next steps

Once the core loop is validated against real data end-to-end, continue down the build order in `TrendPulse_Build_Prompt_v2.md`: Clerk auth + workspace management, multi-chat persistence UI, usage dashboard, API keys, MCP setup, billing, admin upload UI, landing page — each with its own critic-loop design pass now that a live OpenAI key exists to run it.
