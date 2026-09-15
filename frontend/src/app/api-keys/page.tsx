"use client";

import { useEffect, useState } from "react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { api, API_BASE_URL, type ApiKeyRow } from "@/lib/api";
import { useCurrentUser } from "@/lib/current-user-context";

export default function ApiKeysPage() {
  const { workspace_id: workspaceId } = useCurrentUser();
  const [keys, setKeys] = useState<ApiKeyRow[]>([]);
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
  };
  useEffect(load, [workspaceId]);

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

  return (
    <AppShell>
      <div className="mx-auto max-w-3xl space-y-6 px-4 py-6">
        <h1 className="text-lg font-semibold">API Keys</h1>
        <p className="text-sm text-muted-foreground">
          Query trend data programmatically without the chat interface. API calls consume from
          this workspace&apos;s shared query budget.
        </p>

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
            placeholder='e.g. "Weekly Report Script"'
            className="flex-1 rounded-md border border-border bg-transparent px-3 py-1.5 text-sm outline-none placeholder:text-muted-foreground focus:border-primary/50"
            onKeyDown={(e) => e.key === "Enter" && create()}
          />
          <Button size="sm" disabled={creating || !newName.trim()} onClick={create}>
            {creating ? "Generating…" : "Generate key"}
          </Button>
        </div>

        {error && <p className="text-sm text-destructive">{error}</p>}

        <div className="space-y-2">
          {keys.length === 0 && <p className="text-sm text-muted-foreground">No API keys yet.</p>}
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

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="mb-2 text-sm font-medium">Sample usage</div>
          <pre className="overflow-x-auto rounded-md bg-background p-3 text-xs text-muted-foreground">
{`curl "${API_BASE_URL || "https://your-domain"}/api/v1/trends?category=Fashion&limit=10" \\
  -H "Authorization: Bearer tp_live_..."`}
          </pre>
          <pre className="mt-2 overflow-x-auto rounded-md bg-background p-3 text-xs text-muted-foreground">
{`import requests
r = requests.get(
    "${API_BASE_URL || "https://your-domain"}/api/v1/trends/Glass Skin Routine",
    headers={"Authorization": "Bearer tp_live_..."},
)
print(r.json())`}
          </pre>
        </div>
      </div>
    </AppShell>
  );
}
