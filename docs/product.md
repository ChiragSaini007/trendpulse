# product.md — TrendPulse Product Documentation

---

## Tiers

| Tier | Monthly Queries | Monthly Token Budget | Monthly Price |
|---|---|---|---|
| Starter | 50 | 500,000 | ₹4–5L |
| Professional | 150 | 2,000,000 | ₹8–10L |
| Enterprise | Unlimited | 10,000,000 | ₹15–20L |

Dual gate: a workspace hits its limit when **either** dimension is exhausted, whichever comes
first. Off-topic rejections and injection blocks never consume either budget.

**Additional pricing:**
- Extra category beyond tier: ₹1.5L/month
- Token top-up: 500K tokens = ₹25,000 · 2M tokens = ₹75,000

**Category access by tier:**
- Starter — any 2 categories, chosen at onboarding
- Professional — any 4 categories
- Enterprise — all 7 + brand/BG (business group) mapping

Locked categories are visible but blurred with an upgrade CTA — never hidden. Limit hits are a
tasteful inline prompt, never a hard modal block.

---

## The 7 Categories

1. **Beauty & Personal Care** — Skin, Makeup, Hair, Fragrance, Men's Grooming, Bath & Body
2. **Fashion** — Clothing, Footwear, Accessories, Innerwear, Jewellery
3. **Food & Nutrition** — Beverages, Health Food, Recipes, Ingredients, Packaged Food
4. **Home & Decor** — Furniture, Furnishings, Cleaning, Home Improvement
5. **Health & Wellness** — Fitness, Mental Wellness, Supplements
6. **Travel** — Destinations, Experiences, Hospitality
7. **Entertainment & Lifestyle** — Cultural trends, Trending Audio, Content Formats

**Data reality:** the weekly source CSV's `category` column is a much finer-grained taxonomy
(e.g. "Colour Cosmetics", "Tea", "Dance") that doesn't match these 7 names directly. A mapping
table (documented in `tech.md`) resolves each raw category onto one of the 7 above. Some raw
categories (Automobile, Politics, News, Animals, Books, Technology, Electronics, Shopping) fall
outside all 7 and are intentionally excluded from category-gated access — they're ingested and
exist in the data, but a brand manager can't scope a query to them and they don't count against
any tier's category allotment.

---

## Workspaces & Roles

- One workspace per account at onboarding (name, company, initial category selection).
- Roles: **Owner** (full access, billing, invites), **Analyst** (chat + export), **Viewer**
  (read-only chat).
- Query/token budget is one shared pool per workspace across all members.
- Team members invited by email, join as Analyst or Viewer.

---

## Scope

**In scope (v1):**
- Chat-based Instagram trend intelligence across the 7 categories above
- Weekly CSV ingestion by an admin (no live crawler)
- Hybrid (keyword + semantic) retrieval grounded strictly in ingested data
- Three-tier pricing with dual query/token gating
- Workspace/team management, usage dashboard, API keys, MCP connector, billing/top-ups
- Security layer: prompt injection blocking, off-topic rejection, fraud flagging/auto-suspend

**Explicitly out of scope (v1):**
- Client-facing dashboard/BI builder (this is chat-first, not a dashboard product — see
  design.md's critique of Brandwatch/Talkwalker)
- TikTok / YouTube / any non-Instagram platform
- Creator contracting, outreach, or campaign management tooling
- Live crawling — data freshness is entirely a function of the weekly admin CSV upload

---

## Data Ingestion

- **Cadence:** weekly, manual, admin-triggered via `/admin/upload`.
- **Ownership:** internal admin role only.
- **Freshness:** `last_upload_at` is tracked internally (drives an admin-only sidebar
  indicator) and is **never** shown to brand managers — the product experience is that data is
  always current. No "refreshed X days ago" messaging anywhere in the brand-manager-facing UI.
- Upserts on `trend_id`. Every upload reports records ingested / updated / skipped (with
  reasons) and is logged to upload history.

---

## API & MCP Offering

- Brand managers can generate named API keys to query trend data programmatically
  (`/api-keys`), consuming the same workspace query/token budget as chat.
- An MCP connector (`/mcp`) exposes trend data as a tool callable from Claude Desktop, a custom
  ChatGPT GPT, or any MCP-compatible client, so a brand manager can ask their own LLM tool
  trend questions without opening the TrendPulse UI.

---

## Empty States

| State | Copy |
|---|---|
| Database empty | "No trend data available. Your admin will upload this week's data shortly." |
| Category locked | Blurred trend cards + upgrade CTA |
| Query limit hit | "You've used all your queries this month. Upgrade for more." |
| Token limit hit | "You've reached your monthly token budget. Top up or upgrade to continue." |
| Ambiguous query | Clarifying question, never an error |
| Off-topic query | "TrendPulse is built for Instagram trend intelligence. Ask me about what's trending, which creators are active, or how a trend is performing." |
| Injection detected | "That query can't be processed. Please ask about Instagram trends." |
| New chat, no messages | "Ask anything about what's trending on Instagram across Beauty, Fashion, Food, and more." |

No mock data is ever seeded — the database starts empty and is populated only by real CSV
uploads.

---

## Security Policy Summary

Every message passes through, in order: suspension check → prompt-injection pattern match
(hard block, logged, contributes to fraud flag count) → rate-abuse check (>10 queries/60s) →
budget check (query + token dual gate) → off-topic classification (GPT-4o-mini) → taxonomy
mapping → intent classification → retrieval → GPT-4o answer. A user is auto-suspended after 3
accumulated security flags (injection attempts, rate abuse, or extraction-pattern queries);
suspension triggers an admin alert.

---

## Known Data Gaps (v1)

The source CSV does not include creator follower counts, creator tiers (nano/micro/mid/macro/
mega), audio track data, or sample post URLs/previews. The product does not fabricate these —
creator cards show handle only; the "top audio" and "sample post preview" UI elements described
in the original build brief are not rendered until a future CSV export includes that data.
