# tech.md — TrendPulse Technical Documentation

Source of truth for stack choices, schema, and implementation. Updated after every
significant decision.

---

## Stack

| Layer | Choice | Notes |
|---|---|---|
| Frontend | Next.js + Tailwind + shadcn/ui | per spec |
| Backend | FastAPI (Python 3.14, async) | per spec |
| Database | Supabase (Postgres), via `asyncpg` | **deviation from spec** — see note below |
| Vector DB | Pinecone (serverless, cosine, 1536-dim) | per spec |
| LLM | OpenAI GPT-4o | per spec |
| Classifier / critic / extractor | GPT-4o-mini | per spec |
| Auth | Clerk | per spec — wired in Phase 2 (workspace/auth), not part of the core loop |

**Database migration note:** the spec originally called for MongoDB. Switched to Supabase
(Postgres) at explicit request mid-build. Connects via `asyncpg` directly to the Supabase
project's Postgres connection string (`SUPABASE_DB_URL`), not the `supabase-py`/PostgREST
client — hybrid retrieval needs native full-text search (`tsvector`/`websearch_to_tsquery`) and
JSONB queries that are far more natural in raw SQL than PostgREST's REST-style query builder.
Supabase still owns hosting, backups, and dashboard visibility into the same tables; using
asyncpg doesn't opt out of that. `SUPABASE_URL`/`SUPABASE_ANON_KEY` are captured in `.env` but
unused by the backend today — reserved for a possible future `supabase-py` use (realtime
subscriptions, storage) if a later phase needs it. All Mongo-document-shaped collections became
Postgres tables 1:1 (see "Postgres (Supabase) Schema" below); the array/dict CSV fields that
were stored as raw sub-documents in Mongo now split naturally into Postgres `text[]` (flat
string lists: `top_concepts`, `top_hooks`, `top_audio`, `top_creators`, `sample_posts`) and
`jsonb` (nested objects: time series, percent-split breakdowns, creator/brand->shortcode maps).

**Environment note:** the local machine runs Python 3.14. `pydantic-core`'s pinned wheel build
failed against 3.14 (PyO3 doesn't yet support it); resolved by relaxing all backend
`requirements.txt` pins from `==` to `>=` so pip resolves current, 3.14-compatible wheels.
Documented here per the build prompt's "choose the next best alternative, document, don't
stop the build" instruction.

---

## CSV Schema Deviation — Important

The build prompt's assumed CSV schema (28 columns, `|`-pipe-separated arrays) does not match
the actual source file `galleri5-trends-export-04092026-UPDATED.csv` (26 columns). The ingest
pipeline (`backend/app/ingest/csv_ingest.py`) is validated against the **real** schema:

**Real columns (26):**
```
trend_id, trend_name, type, lifecycle_stage, business_group, category, description,
post_count, unique_creators, total_engagement, avg_engagement, velocity_volume_WoW,
velocity_engagement_WoW, weekly_posts, weekly_avg_engmt, gender_split, region_split,
top_concepts, top_hooks, top_formats, languages, organic_vs_paid, top_creators, top_brands,
HUL_brands_mapping, NON_HUL_Competitor_mapping
```

**Deviations from the build prompt's assumed schema:**

1. **Delimiter is `; ` not `|`.** `top_concepts`, `top_hooks` are semicolon-separated, not
   pipe-separated. Parsed by `parse_semicolon_list()` in `ingest/parsers.py`, deduped.
2. **`category` is a micro-category, not one of the 7 sellable categories.** Real values seen:
   `Fashion, Travel, Colour Cosmetics, Sports, Automobile, Dance, Romance,
   Religion & Spirituality, Foods, Culture, Music, Comedy, Home & Hygiene, Politics, Animals,
   Lakme Salon, Pro Beauty And UI, Lifestyle, Beauty, Tea, Home & Living, Technology, Books,
   Hair Care, News, Shopping, People & Lifestyle, Food & Beverage, Events, Self-Improvement,
   Electronics, Skin Care`. A static mapping table (`ingest/category_map.py`) maps each onto
   one of the 7 TrendPulse categories. Categories with no reasonable commercial mapping
   (`Automobile, Politics, Animals, News, Books, Technology, Electronics, Shopping`) are left
   unmapped — the trend is still ingested and retrievable directly, but flagged
   `is_scoped = False` and excluded from category-gated chat/API/tier access. Validated
   against the actual 64-row export: 53 rows scoped, 11 unscoped. `raw_category` (the
   original CSV value) is preserved on every record for traceability.
3. **`top_creators`, `top_brands`, `HUL_brands_mapping`, `NON_HUL_Competitor_mapping` are
   inline JSON objects** mapping `{handle_or_brand: [instagram_post_shortcode, ...]}`, not
   pipe-separated handle lists. `top_creators` is stored both as a flat handle list (for card
   rendering) and as the full `creator_post_map` (handle -> shortcodes, for potential future
   sample-post linking).
4. **`weekly_posts` and `weekly_avg_engmt`** are inline JSON arrays of
   `{time_period, value}` — a real per-week time series, parsed as-is. (`weekly_avg_engmt` is
   the real column name; the spec called it `weekly_avg_engagement` — mapped on ingest, stored
   under the Trend model's `weekly_avg_engagement` field.)
5. **`gender_split`, `region_split`, `languages`, `organic_vs_paid`, `top_formats`** are
   `; `-separated `"Label X%"` pairs, parsed into `{label: percentage}` dicts by
   `parse_label_percent_pairs()`.
6. **Percent fields** (`velocity_volume_WoW`, `velocity_engagement_WoW`) arrive as strings like
   `"775.0%"` / `"-25.3%"` — parsed to float via `parse_percent()`.
7. **`lifecycle_stage` values in the real data are only `Emerging` / `Dormant`** (55/9 of 64
   rows) — not the full 5-stage spec set (`Emerging/Accelerating/Peak/Decelerating/Stable`).
   The full 5-stage taxonomy and its color mapping is still implemented (`models/taxonomy.py`)
   for forward compatibility with future uploads; `Dormant` is mapped to the same grey
   (`#6B7280`) as `Stable` rather than inventing a new color not in the spec.
8. **Five spec columns are absent from the real export**: `subcategory`, `top_audio`,
   `sample_posts`, `first_detected_at`, `last_updated_at`. Per explicit instruction, these are
   **not inferred or fabricated** — the `Trend` model keeps them as `Optional`/empty, the
   ingest pipeline accepts them if a future CSV includes them (`OPTIONAL_COLUMNS` in
   `csv_ingest.py`) but never guesses a value when absent. The chat UI and API responses only
   render fields that are actually populated, per the build prompt's own instruction to
   "cross-reference with actual CSV fields before rendering."
   - Practical consequence: creator cards show handle only — no avatar, no tier badge
     (nano/micro/mid/macro/mega), no follower count — because the source data contains none of
     that. Sample post previews are not rendered for the same reason (though `top_creators`'
     JSON values are real Instagram post shortcodes, `https://instagram.com/p/{shortcode}/` —
     not surfaced yet since `sample_posts` was explicitly scoped out for this pass).

---

## Postgres (Supabase) Schema

Full DDL lives in `backend/app/schema.sql` (idempotent — run automatically on backend startup
via `services/db.py::ensure_schema`, and safe to paste directly into the Supabase SQL editor).
See `backend/app/models/*.py` for the Pydantic models used to construct/validate a row's data
before writing.

- **`trends`** — one row per `trend_id` (primary key). Columns mirror the `Trend` model
  (`models/trend.py`) field-for-field. A generated, stored `search_vector tsvector` column
  (weighted: trend_name > description > concepts/hooks) backs keyword search — see Query
  Classifier & Retrieval below.
- **`users`** — Clerk `user_id`, workspace membership, role, per-user usage counters (for the
  per-member usage dashboard breakdown), `security_flags` (jsonb array), `suspended`.
- **`workspaces`** — tier, unlocked/extra categories (`text[]`), shared
  `queries_used_this_month` / `tokens_used_this_month` / `token_top_up_balance`, `members`
  (jsonb array), billing cycle.
- **`conversations`** — `messages` (jsonb array of `Message` objects, appended to with
  `messages || EXCLUDED.messages` on each turn rather than a separate messages table — chat
  history is always read/written as a whole conversation, so this avoids a join for the
  hottest read path), `category_scope`, `token_usage_total`, workspace-scoped.
- **`usage_logs`** — one row per query (chat, API key, or MCP), including `intent_type` and
  `mapped_category` for QA of the taxonomy mapper, and `blocked_reason` when a query was
  rejected.
- **`api_keys`** — hashed key, prefix shown in UI, per-key rate limit, `is_mcp_key`, revocation
  state.
- **`security_logs`** — one row per prompt-injection attempt: `user_id`, `timestamp`, SHA-256
  `message_hash` (the raw injected text is never stored, only its hash, per spec's "log with
  message hash" instruction).
- **`rate_events`** — sliding-window event log (`user_id`, `total_tokens`, `timestamp`) used by
  the fraud module for both the >10-queries/60s rate check and the extraction-pattern check
  (3+ consecutive high-token-cost queries).
- **`admin_alerts`** — written when a user is auto-suspended after 3 security flags.
- **`upload_history`** — one row per CSV upload: filename, uploaded_by, timestamp, counts,
  capped list of skip reasons.
- **`meta`** — small key/value table for globals; currently holds `last_upload_at`
  (`services/db.py`'s replacement for the old Mongo `{trend_id: "__meta__"}` sentinel
  document — a proper table is the more natural fit in a relational schema). Admin-UI-only
  freshness indicator, never exposed to brand managers, per spec.

Indexes: primary keys on all id columns; a GIN index on `trends.search_vector` for keyword
search; btree indexes on `trends.category`/`trends.lifecycle_stage` for metric-query filtering;
`conversations.workspace_id`, `usage_logs (workspace_id, timestamp)`, and
`rate_events (user_id, timestamp)` for their respective hot lookup paths.

---

## Pinecone

- Index: serverless, AWS `us-east-1`, cosine metric, 1536 dimensions (matches
  `text-embedding-3-small`).
- Vector ID = `trend_id`.
- Metadata stored per spec: `trend_id, category, subcategory, lifecycle_stage, type`
  (`subcategory` is `""` for all current records — see schema deviation #8 above).
- Embedding document composition (`services/embeddings.py::build_embedding_document`) follows
  the spec's template exactly, with the `subcategory`/`top_audio` clauses omitted (not
  rendered as `"None"`) when those fields are empty, since they don't exist in this dataset.
  Only semantic fields are embedded — metric fields (post_count, engagement, velocity) live in
  Postgres only, per spec.

---

## Query Classifier & Retrieval

Intent types (`services/query_classifier.py`): `metric | semantic | specific_lookup |
comparison | creator | ambiguous` — GPT-4o-mini call, JSON response format, temperature 0.
`ambiguous` short-circuits before any retrieval and returns a clarifying question
(`services/gpt.py::generate_clarifying_question`), per spec's retrieval table.

Taxonomy mapping (`services/taxonomy_mapping.py`) uses the spec's verbatim
`TAXONOMY_MAPPING_PROMPT`, runs before retrieval, and its `rewritten_query` is what's actually
passed to hybrid search — the original query and mapped result are both logged to
`usage_logs` for QA, per spec.

Hybrid search (`services/hybrid_search.py::hybrid_search`) implements the spec's pseudocode:
Postgres full-text keyword search (`websearch_to_tsquery` against `trends.search_vector`,
ranked with `ts_rank`) + Pinecone ANN, merged and deduplicated by `trend_id` with Pinecone
results ranked first. All retrieval functions accept `allowed_categories` (the workspace's
tier-unlocked set) and filter on it server-side — category tier-gating is enforced at the
retrieval layer, not just hidden in the UI.

---

## Response Composition — Implementation Note

The spec's GPT-4o system prompt (used **verbatim**, `services/gpt.py::SYSTEM_PROMPT`) instructs
the model to write follow-up suggestions inline as prose (rule 6). That's unreliable to parse
into clickable UI chips. Resolution: the verbatim prompt drives the streamed, user-facing
answer text exactly as the spec requires (`stream_chat_answer`, single call, `stream=True`,
`stream_options={"include_usage": True}` so token accounting comes from the same call that
produced the visible text — no second shadow call, which would double-charge the workspace's
token budget and risk the streamed text diverging from the accounted text). After the stream
completes, a second lightweight GPT-4o-mini call (`extract_structured_response`) turns the
finished answer into `{so_what, follow_ups[], is_clarifying}` for the UI.

Trend cards are **never** derived from GPT's text — they come directly from the hybrid-search
retrieval results (`routes/chat.py::_card_fields`), so only fields that actually exist in the
CSV are ever rendered (see schema deviation #8).

---

## Security & Guardrails

- **Injection detection** (`security/injection.py`): exact pattern list and function from the
  spec, verbatim. Hard block before any LLM call. Logged with `user_id`, timestamp, and a
  SHA-256 hash of the message (not the raw text).
- **Off-topic detection** (`security/off_topic.py`): GPT-4o-mini, exact system prompt from
  spec, temperature 0. No budget consumed on rejection.
- **Fraud detection** (`security/fraud.py`): rate abuse (>10 queries/60s, via `rate_events`
  sliding window), extraction-pattern (3 consecutive queries each ≥8,000 total tokens —
  threshold chosen as roughly 4x a typical single-trend-lookup cost; tune after real usage
  data exists), and injection attempts all push onto `users.security_flags[]`. 3rd flag
  auto-suspends the account (`suspended: true`) and writes an `admin_alerts` row.

## Token Counting & Budget

Dual-gate exactly as spec: a workspace is blocked when **either** `queries_used_this_month` or
`tokens_used_this_month` (+ any purchased top-up balance) reaches its tier limit, checked
before every query (`services/token_counter.py::check_budget`), deducted from both the
workspace (shared pool) and the querying user (per-member dashboard breakdown) after each
answer. ≥95% depletion on either gate surfaces an inline warning before the next query, per
spec. Off-topic rejections, injection blocks, and ambiguous-query clarifications never reach
`deduct_usage`.

## End-to-End Verification & Bugs Found

Once real Supabase + Pinecone + OpenAI credentials were live, the full core loop was run
against the actual `galleri5-trends-export` dataset through the live API and the browser UI —
not just unit-level checks. That surfaced four real bugs, all fixed and re-verified:

1. **`asyncpg` timestamptz encoding.** `upload_history."timestamp"` was fed an ISO string
   (`datetime.isoformat()`); asyncpg's binary protocol requires a native `datetime` object for
   a `timestamptz` column and raised `DataError`. Fixed in `ingest/csv_ingest.py` — a `.jsonb`
   value can hold a string timestamp (no native JSON datetime type), a real `timestamptz`
   column cannot.
2. **Off-topic classifier false positives** (`security/off_topic.py`). Three distinct, verified
   failure modes with the original spec-template prompt, all fixed with an anchored prompt +
   few-shot examples (25-query regression battery, 0 failures after fixes — see the module's
   docstring for full detail):
   - Every query containing the word "Fashion" was misclassified OFF_TOPIC (identical phrasing
     with "Beauty" worked) — would have silently blocked the single largest category in the
     dataset.
   - "Tell me about \<specific trend name\>" — the `specific_lookup` intent's core query
     pattern — was misclassified OFF_TOPIC whenever the name wasn't public-knowledge-recognizable.
   - The spec's own worked example for an ambiguous query, bare "what's trending?", was itself
     misclassified OFF_TOPIC, which would have hard-blocked it before it ever reached the
     ambiguous-intent clarifying-question path.
3. **Intent classification ran on the taxonomy-rewritten query, not the original message**
   (`routes/chat.py`). `map_query_taxonomy` rewrites phrasing for retrieval quality (e.g. "Tell
   me about Cultural Dance Reels" → "What are the current trends in cultural dance reels?"),
   which destroys the exact-case trend name a `specific_lookup`/`comparison`/`creator` query
   depends on. Classifying the rewrite instead of the original silently misrouted all three of
   those intents into generic semantic search. Fixed by classifying `req.message` directly;
   the rewrite is still used for the actual retrieval call, where normalization helps.
4. **Clarifying question hallucinated a non-existent category** (`services/gpt.py`). The
   original `CLARIFY_PROMPT` gave the model a loose style example ("Beauty, Fashion, Food, or
   another?") with no fixed list, so GPT-4o-mini invented "Technology" as an option — not one
   of the 7 TrendPulse categories. Fixed by passing the workspace's actual unlocked categories
   into the prompt and constraining the model to only offer those.

Also fixed: the `done` SSE event's `token_usage` field was leaking the internal
`stream_chat_answer` event dict (duplicating the full answer text a second time, plus an
unneeded `type` field) instead of the clean `{input_tokens, output_tokens, total_tokens}` shape
the frontend's `TokenUsage` type expects (`routes/chat.py`).

Confirmed working end-to-end after fixes: CSV ingest (64/64 rows, 0 errors) into both Supabase
and Pinecone; full-text search trigger; hybrid search (keyword + semantic); all 6 intent types
routing correctly (`metric`, `semantic`, `specific_lookup`, `comparison`, `creator`,
`ambiguous`); injection blocking; category gating; budget deduction (workspace + per-user, both
verified in Postgres after a real multi-query session); conversation persistence; and the full
browser → API → DB → GPT-4o → streamed-UI path via Playwright.

## API Routes (built so far)

| Route | Method | Purpose |
|---|---|---|
| `/chat/message` | POST (SSE stream) | The core loop |
| `/admin/upload` | POST (multipart) | CSV ingest |
| `/admin/upload/history` | GET | Upload history |
| `/health` | GET | Liveness |

Workspace/auth, usage dashboard, API keys, MCP, billing routes are Phase 2 (post core-loop),
per the agreed build sequencing.

## Environment Variables

```
OPENAI_API_KEY=
SUPABASE_DB_URL=
SUPABASE_URL=
SUPABASE_ANON_KEY=
PINECONE_API_KEY=
PINECONE_INDEX_NAME=trendpulse-trends
CLERK_SECRET_KEY=
CLERK_PUBLISHABLE_KEY=
```

`SUPABASE_DB_URL` is the project's direct Postgres connection string (Supabase dashboard →
Project Settings → Database → Connection string → URI; use the pooled "Transaction" connection
string if available, since the backend holds a small `asyncpg` pool itself).
