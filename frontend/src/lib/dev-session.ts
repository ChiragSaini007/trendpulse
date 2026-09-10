// Placeholder identity until Clerk auth + workspace onboarding are wired (Phase 2 —
// "Auth + workspace" in the build order, after the core loop). The chat interface needs a
// real workspace_id/user_id to call the backend against, so a fixed dev workspace stands in.
// A workspace with this id and a "professional" tier must exist in Supabase (Postgres) for the
// chat UI to work end-to-end — create one via psql/the Supabase SQL editor once
// SUPABASE_DB_URL is live (see README.md "Seed a dev workspace").

export const DEV_WORKSPACE_ID = "dev-workspace";
export const DEV_USER_ID = "dev-user";
export const DEV_WORKSPACE_TIER: "starter" | "professional" | "enterprise" = "professional";
export const DEV_UNLOCKED_CATEGORIES = [
  "Beauty & Personal Care",
  "Fashion",
  "Food & Nutrition",
  "Entertainment & Lifestyle",
];
