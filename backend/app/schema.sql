-- TrendPulse schema — Supabase/Postgres. Idempotent (CREATE ... IF NOT EXISTS throughout) so
-- it's safe to run on every backend startup and directly in the Supabase SQL editor.
--
-- Design note (tech.md): array-of-string CSV fields (top_concepts, top_hooks, top_audio,
-- top_creators, sample_posts) map to native Postgres text[]. Nested dict/object fields
-- (weekly time series, percent-split breakdowns, creator/brand -> post-shortcode maps) map to
-- jsonb, mirroring how they arrive from the source CSV's inline JSON cells.

CREATE TABLE IF NOT EXISTS trends (
  trend_id text PRIMARY KEY,
  trend_name text NOT NULL,
  type text NOT NULL,
  lifecycle_stage text NOT NULL,
  business_group text NOT NULL,
  category text,
  raw_category text NOT NULL,
  subcategory text,
  description text NOT NULL DEFAULT '',
  post_count integer NOT NULL DEFAULT 0,
  unique_creators integer NOT NULL DEFAULT 0,
  total_engagement bigint NOT NULL DEFAULT 0,
  avg_engagement double precision NOT NULL DEFAULT 0,
  velocity_volume_wow double precision,
  velocity_engagement_wow double precision,
  weekly_posts jsonb NOT NULL DEFAULT '[]',
  weekly_avg_engagement jsonb NOT NULL DEFAULT '[]',
  gender_split jsonb NOT NULL DEFAULT '{}',
  region_split jsonb NOT NULL DEFAULT '{}',
  languages jsonb NOT NULL DEFAULT '{}',
  organic_vs_paid jsonb NOT NULL DEFAULT '{}',
  top_formats jsonb NOT NULL DEFAULT '{}',
  top_concepts text[] NOT NULL DEFAULT '{}',
  top_hooks text[] NOT NULL DEFAULT '{}',
  top_audio text[] NOT NULL DEFAULT '{}',
  top_creators text[] NOT NULL DEFAULT '{}',
  creator_post_map jsonb NOT NULL DEFAULT '{}',
  top_brands jsonb NOT NULL DEFAULT '{}',
  hul_brands_mapping jsonb NOT NULL DEFAULT '{}',
  non_hul_competitor_mapping jsonb NOT NULL DEFAULT '{}',
  sample_posts text[] NOT NULL DEFAULT '{}',
  first_detected_at text,
  last_updated_at text,
  is_scoped boolean NOT NULL DEFAULT true,
  -- Not a GENERATED column: Postgres classifies to_tsvector('english', ...) as non-immutable
  -- (the 'english' text-search config name resolves through a catalog lookup), which
  -- STORED generated columns reject outright. A BEFORE INSERT/UPDATE trigger (below) computes
  -- this instead — functionally equivalent, no immutability restriction.
  search_vector tsvector,
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS trends_search_idx ON trends USING GIN (search_vector);
CREATE INDEX IF NOT EXISTS trends_category_idx ON trends (category);
CREATE INDEX IF NOT EXISTS trends_lifecycle_idx ON trends (lifecycle_stage);
-- Generated once per trend, lazily, by routes/trend_images.py — cached permanently so a trend
-- is never re-generated on later views. Added via ALTER for the same reason as
-- workspaces.brand_name below: ensure_schema() re-runs this file verbatim on every startup.
ALTER TABLE trends ADD COLUMN IF NOT EXISTS image_url text;

CREATE OR REPLACE FUNCTION trends_search_vector_update() RETURNS trigger AS $$
BEGIN
  NEW.search_vector :=
    setweight(to_tsvector('english', coalesce(NEW.trend_name, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(NEW.description, '')), 'B') ||
    setweight(to_tsvector('english', coalesce(array_to_string(NEW.top_concepts, ' '), '')), 'C') ||
    setweight(to_tsvector('english', coalesce(array_to_string(NEW.top_hooks, ' '), '')), 'C');
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trends_search_vector_trigger ON trends;
CREATE TRIGGER trends_search_vector_trigger
  BEFORE INSERT OR UPDATE ON trends
  FOR EACH ROW EXECUTE FUNCTION trends_search_vector_update();

CREATE TABLE IF NOT EXISTS workspaces (
  workspace_id text PRIMARY KEY,
  name text NOT NULL,
  company text NOT NULL,
  tier text NOT NULL DEFAULT 'starter',
  unlocked_categories text[] NOT NULL DEFAULT '{}',
  extra_categories text[] NOT NULL DEFAULT '{}',
  members jsonb NOT NULL DEFAULT '[]',
  queries_used_this_month integer NOT NULL DEFAULT 0,
  tokens_used_this_month bigint NOT NULL DEFAULT 0,
  token_top_up_balance bigint NOT NULL DEFAULT 0,
  billing_cycle_start text,
  billing_cycle_reset_day integer NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now()
);
-- Brand guideline for Generate Report (routes/reports.py) — steers the GPT-written tone and
-- the auto-matched Gamma theme. Added via ALTER since `ensure_schema()` re-runs this file
-- verbatim on every startup and CREATE TABLE IF NOT EXISTS is a no-op against an
-- already-existing table, so new columns on an existing table must be ALTER'd in, not just
-- added to the CREATE TABLE block above.
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS brand_name text;
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS brand_tagline text;
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS brand_tone text;

CREATE TABLE IF NOT EXISTS users (
  user_id text PRIMARY KEY,
  email text NOT NULL,
  workspace_id text REFERENCES workspaces(workspace_id),
  role text NOT NULL DEFAULT 'viewer',
  queries_used_this_month integer NOT NULL DEFAULT 0,
  tokens_used_this_month bigint NOT NULL DEFAULT 0,
  security_flags jsonb NOT NULL DEFAULT '[]',
  suspended boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS conversations (
  conversation_id text PRIMARY KEY,
  workspace_id text NOT NULL REFERENCES workspaces(workspace_id),
  created_by text NOT NULL,
  title text NOT NULL DEFAULT 'New chat',
  category_scope text,
  messages jsonb NOT NULL DEFAULT '[]',
  token_usage_total bigint NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now(),
  last_active_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS conversations_workspace_idx ON conversations (workspace_id);

CREATE TABLE IF NOT EXISTS usage_logs (
  log_id text PRIMARY KEY,
  workspace_id text NOT NULL,
  user_id text NOT NULL,
  conversation_id text,
  query_text text NOT NULL,
  intent_type text,
  mapped_category text,
  input_tokens integer NOT NULL DEFAULT 0,
  output_tokens integer NOT NULL DEFAULT 0,
  total_tokens integer NOT NULL DEFAULT 0,
  blocked_reason text,
  source text NOT NULL DEFAULT 'chat',
  api_key_id text,
  "timestamp" timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS usage_logs_workspace_ts_idx ON usage_logs (workspace_id, "timestamp" DESC);

CREATE TABLE IF NOT EXISTS api_keys (
  key_id text PRIMARY KEY,
  workspace_id text NOT NULL REFERENCES workspaces(workspace_id),
  name text NOT NULL,
  hashed_key text NOT NULL,
  key_prefix text NOT NULL,
  rate_limit_per_minute integer,
  is_mcp_key boolean NOT NULL DEFAULT false,
  last_used_at timestamptz,
  revoked boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by text NOT NULL
);

CREATE TABLE IF NOT EXISTS security_logs (
  id bigserial PRIMARY KEY,
  user_id text NOT NULL,
  message_hash text NOT NULL,
  "timestamp" timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS rate_events (
  id bigserial PRIMARY KEY,
  user_id text NOT NULL,
  workspace_id text NOT NULL,
  total_tokens integer NOT NULL DEFAULT 0,
  "timestamp" timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS rate_events_user_ts_idx ON rate_events (user_id, "timestamp" DESC);

CREATE TABLE IF NOT EXISTS admin_alerts (
  id bigserial PRIMARY KEY,
  alert_type text NOT NULL,
  user_id text NOT NULL,
  flag_count integer NOT NULL,
  "timestamp" timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS upload_history (
  upload_id text PRIMARY KEY,
  filename text NOT NULL,
  uploaded_by text NOT NULL,
  "timestamp" timestamptz NOT NULL DEFAULT now(),
  status text NOT NULL,
  ingested integer NOT NULL DEFAULT 0,
  updated integer NOT NULL DEFAULT 0,
  skipped integer NOT NULL DEFAULT 0,
  skip_reasons jsonb NOT NULL DEFAULT '[]'
);

-- Billing history. No payment gateway credentials were provided (no Stripe/Razorpay keys), so
-- purchases here are mocked — recorded as succeeded immediately rather than going through a
-- real payment flow. Documented in product.md; swapping in a real gateway later only touches
-- routes/billing.py, not this table.
CREATE TABLE IF NOT EXISTS invoices (
  invoice_id text PRIMARY KEY,
  workspace_id text NOT NULL REFERENCES workspaces(workspace_id),
  description text NOT NULL,
  amount_inr bigint NOT NULL,
  kind text NOT NULL, -- 'plan_upgrade' | 'token_top_up' | 'extra_category'
  status text NOT NULL DEFAULT 'paid',
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS invoices_workspace_idx ON invoices (workspace_id, created_at DESC);

-- Generate Report history (routes/reports.py). status starts 'pending' right after the Gamma
-- generation is kicked off; GET /api/reports/{workspace_id}/{report_id} polls Gamma and flips
-- it to 'ready' (gamma_url populated) or 'failed' (error populated) on read — no background
-- worker needed. input/output/total_tokens record the GPT-4o synthesis cost that was already
-- deducted from the workspace's shared budget via the same deduct_usage() chat.py uses.
CREATE TABLE IF NOT EXISTS reports (
  report_id text PRIMARY KEY,
  workspace_id text NOT NULL REFERENCES workspaces(workspace_id),
  created_by text NOT NULL,
  title text NOT NULL,
  format text NOT NULL, -- 'document' | 'presentation'
  category_scope text[] NOT NULL DEFAULT '{}',
  lifecycle_stage_scope text[] NOT NULL DEFAULT '{}',
  audience text,
  tone text,
  status text NOT NULL DEFAULT 'pending', -- 'pending' | 'ready' | 'failed'
  gamma_generation_id text,
  gamma_url text,
  export_url text,
  error text,
  input_tokens integer NOT NULL DEFAULT 0,
  output_tokens integer NOT NULL DEFAULT 0,
  total_tokens integer NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS reports_workspace_idx ON reports (workspace_id, created_at DESC);

-- Small key/value table for globals — replaces the Mongo "__meta__" sentinel document.
-- Currently holds last_upload_at (admin-only freshness indicator, never shown to brand
-- managers per product.md).
CREATE TABLE IF NOT EXISTS meta (
  key text PRIMARY KEY,
  value jsonb NOT NULL
);
