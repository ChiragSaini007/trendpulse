# CLAUDE.md — session continuity notes

This file is for picking up where the last session left off. For the actual product spec,
schema, and design system, `docs/product.md`, `docs/tech.md`, and `docs/design.md` remain the
source of truth (they predate the aesthetic overhaul below and haven't been updated to reflect
it — treat them as architectural/product reference, not a changelog).

## Where things stand

`main` is deployed to production on Vercel and current as of 2026-09-17. The core build
(chat, hybrid search, workspace/auth, billing, reports, API keys, MCP) was already live before
this round of work; this round was a full aesthetic overhaul plus a handful of real bugs found
along the way. Everything below shipped and is live:

- **Light/dark theme**, light by default, toggle in the nav (`next-themes`). `globals.css` holds
  the light palette in `:root` and the exact prior dark palette in `.dark` — Tailwind's
  `@custom-variant dark` was already wired up, unused, before this.
- **AI-generated trend imagery** — `GET /api/trends/{id}/image`, lazy + cached forever in
  Supabase Storage, `gpt-image-2.5-flare`, photorealistic style (an earlier illustrated style
  was tried and rejected — see prompt in `backend/app/services/trend_images.py`).
- **Landing page** rebuilt: hero, real client logos (Shein India/Unilever/Myntra/H&M/L'Oréal,
  sourced from Wikimedia Commons — real past-client work, not fabricated social proof), stats,
  how-it-works, a real product screenshot, FAQ, closing CTA, footer.
- **Dashboard-wide visual pass** — every tab (Reports, Workspace, Usage, Billing, API Keys, MCP,
  Settings) uses a shared `PageHeader` component (bold icon + title); nav items got icons.
- **Real bugs fixed along the way**, worth knowing about since they were subtle:
  - Chat's input bar could scroll off-screen once a response had enough trend cards to exceed
    the viewport (`ScrollArea` was missing `min-h-0` as a flex child) — reported as "can't send
    a second message." Fixed in `components/ui/scroll-area.tsx`.
  - Usage page's daily charts rendered as one giant block instead of a 30-day chart for
    sparse/new workspaces, because the backend only returned days with activity. Fixed by
    zero-filling the window in `backend/app/routes/usage.py`.
  - `next/image` with `fill` intermittently served a blank result for the landing page's hero
    and product-preview images (reproduced in a real browser, not just automation) — switched
    both to plain `<img>`, same pattern `TrendCard` already used successfully.
  - Workspace-creation 409 ("you already belong to a workspace") was reachable and showed raw
    JSON — `current-user-context.tsx` now redirects an already-workspaced user away from
    `/onboarding`, and `api.ts` surfaces the backend's actual error message.

## Known follow-ups (flagged, not resolved)

- **Landing page stat copy ("1M+ creators", "Daily" refresh) is now inconsistent with the chat
  product's own system prompt**, which still describes the dataset as "a curated pool of
  200,000 Instagram creators" refreshed by manual CSV upload, not a daily automated job. Worth
  reconciling one way or the other before real traffic compares the two.
- `multiplatform` and `google_trends` in `TIER_FEATURES` (`backend/app/models/workspace.py`)
  are advertised-only — no real ingestion pipeline exists for either. Don't build UI that implies
  otherwise; don't gate real routes on them yet.
- `request-demo-button.tsx`'s Cal.com embed is hardcoded to `theme: "dark"` regardless of the
  site's active theme — a deliberate scoping decision made when the theme toggle shipped, not
  an oversight, but worth revisiting.

## Git — a real gotcha, already handled, but know why

**This repo's local git identity is intentionally set to a GitHub noreply address**, not the
account's real email:

```
user.name  = Chirag
user.email = 214092266+ChiragSaini007@users.noreply.github.com
```

Reason: a production deploy got stuck in Vercel's `BLOCKED` state ("commit author did not have
contributing access... Hobby Plan does not support collaboration for private repositories")
because the commit author's email wasn't verified under the `ChiragSaini007` GitHub account
that owns the repo and the Vercel project. The noreply address is inherently tied to that
account with no separate verification step, so committing under it going forward avoids the
block entirely. **Don't change this repo's git identity back to a plain email** unless
`csaini222@gmail.com` (or whatever email is used) is first verified under `ChiragSaini007` on
GitHub — otherwise the next push will block the same way.

If a deployment ever shows `BLOCKED` again, check `https://vercel.com/<team>/trendpulse/<deployment-id>`
directly — the dashboard shows the specific block reason; the Vercel CLI's `inspect`/`ls`
commands reported it as opaque `UNKNOWN` status the whole time this happened, so don't trust
CLI status for this specific failure mode. The real-time status API endpoint (`readyState` field
via `https://api.vercel.com/v6/deployments?projectId=...`) is reliable; the CLI wrapper around
it, and the deployment's own placeholder HTML page (which always server-renders "Deployment is
building" regardless of actual status), are not.

## Branches

- `main` — production, auto-deploys on push via Vercel's GitHub integration.
- `asthetics_improvement` — merged into `main` already (PR #1 + one follow-up merge commit for
  a fix that landed after the PR). Safe to delete locally and on GitHub if you want a clean
  branch list; nothing on it isn't already in `main`.

## Running locally

Two dev servers, same as ever — see `README.md` for full first-time setup:

```bash
# backend
cd backend && source venv/bin/activate && uvicorn app.main:app --reload --port 8000

# frontend
cd frontend && npm run dev
```

All required env vars (Supabase, OpenAI, Pinecone, Clerk, Gamma) are already configured in
Vercel's production environment — check with `vercel env ls production` from the repo root if
something looks unset.
