"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { api, API_BASE_URL, type ApiKeyRow } from "@/lib/api";
import { useCurrentUser } from "@/lib/current-user-context";
import { CATEGORIES } from "@/lib/taxonomy";

const API_ENABLED_TIERS = new Set(["professional", "enterprise"]);

const LIFECYCLE_STAGES = ["Emerging", "Accelerating", "Peak", "Decelerating", "Stable", "Dormant"];

const ENDPOINTS = [
  {
    method: "GET",
    path: "/api/v1/trends",
    summary: "List trends, sorted by post count.",
    params: [
      { name: "category", type: "string", note: `optional — one of: ${CATEGORIES.join(", ")}` },
      { name: "lifecycle_stage", type: "string", note: `optional — one of: ${LIFECYCLE_STAGES.join(", ")}` },
      { name: "limit", type: "integer", note: "optional — default 20, max 100" },
    ],
    returns: "{ trends: Trend[] }",
  },
  {
    method: "GET",
    path: "/api/v1/trends/{trend_name}",
    summary: "Get a single trend by exact name.",
    params: [{ name: "trend_name", type: "string", note: "path param — URL-encode spaces, e.g. Glass%20Skin%20Routine" }],
    returns: "Trend",
  },
  {
    method: "GET",
    path: "/api/v1/meta",
    summary: "Dataset metadata — this workspace's unlocked categories, valid lifecycle stages, last data refresh, and trend counts. Use this to discover valid filter values instead of hardcoding them.",
    params: [],
    returns: "{ categories, lifecycle_stages, last_updated, total_trends, trends_by_lifecycle_stage }",
  },
];

const TREND_FIELDS = [
  { name: "trend_id", type: "string" },
  { name: "trend_name", type: "string" },
  { name: "lifecycle_stage", type: "string" },
  { name: "category", type: "string" },
  { name: "post_count", type: "integer" },
  { name: "velocity_volume_WoW", type: "number" },
  { name: "top_hooks", type: "string[]" },
  { name: "top_creators", type: "string[]" },
  { name: "last_updated", type: "string | null — ISO 8601" },
];

const ERROR_CODES = [
  { code: "401", meaning: "Missing, malformed, or revoked API key" },
  { code: "403", meaning: "API access requires Professional/Enterprise, or that category isn't in this workspace's plan" },
  { code: "404", meaning: "No trend matches that exact name (or it's outside the workspace's plan)" },
  { code: "429", meaning: "Workspace has used all queries for this billing cycle" },
];

export default function ApiKeysPage() {
  const { workspace_id: workspaceId } = useCurrentUser();
  const [keys, setKeys] = useState<ApiKeyRow[]>([]);
  const [tier, setTier] = useState<string | null>(null);
  const [newName, setNewName] = useState("");
  const [creating, setCreating] = useState(false);
  const [revealedKey, setRevealedKey] = useState<{ name: string; key: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    if (!workspaceId) return;
    api
      .listApiKeys(workspaceId)
      .then((r) => setKeys(r.keys))
      .catch((e) => setError(e.message));
    api.getWorkspace(workspaceId).then((w) => setTier((w as { tier: string }).tier));
  };
  useEffect(load, [workspaceId]);

  const apiEnabled = tier !== null && API_ENABLED_TIERS.has(tier);

  const create = async () => {
    if (!newName.trim()) return;
    setCreating(true);
    try {
      const result = await api.createApiKey({ name: newName.trim() });
      setRevealedKey({ name: result.name, key: result.key });
      setNewName("");
      load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setCreating(false);
    }
  };

  const revoke = async (keyId: string) => {
    await api.revokeApiKey(keyId);
    load();
  };

  const baseUrl = API_BASE_URL || (typeof window !== "undefined" ? window.location.origin : "");

  return (
    <AppShell>
      <div className="mx-auto max-w-3xl space-y-6 px-4 py-6">
        <div className="flex items-center gap-2">
          <h1 className="text-lg font-semibold">API Keys</h1>
          <span className="rounded-full border border-border px-2 py-0.5 text-[10px] text-muted-foreground">
            Professional &amp; Enterprise
          </span>
        </div>
        <p className="text-sm text-muted-foreground">
          Query trend data programmatically without the chat interface. API calls consume from
          this workspace&apos;s shared query budget.
        </p>

        {tier !== null && !apiEnabled && (
          <div className="rounded-lg border border-primary/40 bg-primary/10 p-4">
            <div className="text-sm font-medium">API access isn&apos;t included in your plan</div>
            <p className="mt-1 text-xs text-muted-foreground">
              Programmatic API access is available on the Professional and Enterprise plans —
              MCP is included on every plan, see the MCP tab. Upgrade to generate an API key; the
              endpoints below show what you&apos;ll get.
            </p>
            <Link href="/billing">
              <Button size="sm" className="mt-3">
                View plans
              </Button>
            </Link>
          </div>
        )}

        {revealedKey && (
          <div className="rounded-lg border border-primary/40 bg-primary/10 p-4">
            <div className="text-sm font-medium">
              &ldquo;{revealedKey.name}&rdquo; created — copy this now, it won&apos;t be shown again
            </div>
            <code className="mt-2 block break-all rounded-md bg-background px-3 py-2 text-xs">{revealedKey.key}</code>
            <Button size="sm" variant="outline" className="mt-2" onClick={() => setRevealedKey(null)}>
              Done
            </Button>
          </div>
        )}

        <div className="flex gap-2 rounded-lg border border-border bg-card p-4">
          <input
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            disabled={!apiEnabled}
            placeholder={apiEnabled ? 'e.g. "Weekly Report Script"' : "Upgrade to Professional or Enterprise to generate a key"}
            className="flex-1 rounded-md border border-border bg-transparent px-3 py-1.5 text-sm outline-none placeholder:text-muted-foreground focus:border-primary/50 disabled:cursor-not-allowed disabled:opacity-50"
            onKeyDown={(e) => e.key === "Enter" && create()}
          />
          <Button size="sm" disabled={!apiEnabled || creating || !newName.trim()} onClick={create}>
            {creating ? "Generating…" : "Generate key"}
          </Button>
        </div>

        {error && <p className="text-sm text-destructive">{error}</p>}

        <div className="space-y-2">
          {keys.length === 0 && (
            <p className="text-sm text-muted-foreground">No API keys yet — create one to start calling the API.</p>
          )}
          {keys.map((k) => (
            <div
              key={k.key_id}
              className="flex items-center justify-between rounded-lg border border-border bg-card px-4 py-3"
            >
              <div>
                <div className="flex items-center gap-2 text-sm">
                  <span className={k.revoked ? "text-muted-foreground line-through" : "text-foreground"}>{k.name}</span>
                  {k.is_mcp_key && <span className="rounded-full border border-border px-1.5 py-0.5 text-[10px] text-muted-foreground">MCP</span>}
                </div>
                <div className="mt-0.5 font-mono text-xs text-muted-foreground">{k.key_prefix}</div>
                <div className="mt-0.5 text-xs text-muted-foreground">
                  Last used: {k.last_used_at ? new Date(k.last_used_at).toLocaleString() : "never"}
                </div>
              </div>
              {!k.revoked && (
                <Button size="sm" variant="outline" onClick={() => revoke(k.key_id)}>
                  Revoke
                </Button>
              )}
            </div>
          ))}
        </div>

        <div className="space-y-3 rounded-lg border border-border bg-card p-4">
          <div>
            <div className="text-sm font-medium">API documentation</div>
            <p className="mt-1 text-xs text-muted-foreground">
              Base URL: <code className="rounded bg-background px-1.5 py-0.5">{baseUrl}</code> · Auth:{" "}
              <code className="rounded bg-background px-1.5 py-0.5">Authorization: Bearer &lt;key&gt;</code> · each call
              consumes 1 query from this workspace&apos;s shared monthly budget, same as chat.
            </p>
          </div>

          {ENDPOINTS.map((ep) => (
            <div key={ep.path} className="rounded-md border border-border p-3">
              <div className="flex items-center gap-2 font-mono text-xs">
                <span className="rounded bg-primary/15 px-1.5 py-0.5 font-sans font-medium text-primary">{ep.method}</span>
                <span className="text-foreground">{ep.path}</span>
              </div>
              <p className="mt-1.5 text-xs text-muted-foreground">{ep.summary}</p>
              <div className="mt-2 space-y-1">
                {ep.params.map((p) => (
                  <div key={p.name} className="flex gap-2 text-[11px]">
                    <code className="shrink-0 text-foreground">{p.name}</code>
                    <span className="shrink-0 text-muted-foreground/70">{p.type}</span>
                    <span className="text-muted-foreground">{p.note}</span>
                  </div>
                ))}
              </div>
              <div className="mt-2 text-[11px] text-muted-foreground">
                Returns: <code className="text-foreground">{ep.returns}</code>
              </div>
            </div>
          ))}

          <div>
            <div className="mb-1.5 text-xs font-medium text-foreground">Trend object</div>
            <div className="grid grid-cols-2 gap-x-4 gap-y-1 sm:grid-cols-3">
              {TREND_FIELDS.map((f) => (
                <div key={f.name} className="text-[11px]">
                  <code className="text-foreground">{f.name}</code>{" "}
                  <span className="text-muted-foreground">{f.type}</span>
                </div>
              ))}
            </div>
          </div>

          <div>
            <div className="mb-1.5 text-xs font-medium text-foreground">Error codes</div>
            <div className="space-y-0.5">
              {ERROR_CODES.map((e) => (
                <div key={e.code} className="flex gap-2 text-[11px]">
                  <code className="shrink-0 text-destructive">{e.code}</code>
                  <span className="text-muted-foreground">{e.meaning}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="mb-2 text-sm font-medium">Sample usage</div>
          <pre className="overflow-x-auto rounded-md bg-background p-3 text-xs text-muted-foreground">
{`curl "${baseUrl}/api/v1/trends?category=Fashion&limit=10" \\
  -H "Authorization: Bearer tp_live_..."`}
          </pre>
          <pre className="mt-2 overflow-x-auto rounded-md bg-background p-3 text-xs text-muted-foreground">
{`import requests
r = requests.get(
    "${baseUrl}/api/v1/trends/Glass Skin Routine",
    headers={"Authorization": "Bearer tp_live_..."},
)
print(r.json())`}
          </pre>
          <pre className="mt-2 overflow-x-auto rounded-md bg-background p-3 text-xs text-muted-foreground">
{`curl "${baseUrl}/api/v1/meta" \\
  -H "Authorization: Bearer tp_live_..."`}
          </pre>
        </div>
      </div>
    </AppShell>
  );
}
