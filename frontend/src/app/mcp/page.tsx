"use client";

import { useState } from "react";
import { Plug } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import { api, API_BASE_URL } from "@/lib/api";
import { useCurrentUser } from "@/lib/current-user-context";

const SAMPLE_QUERIES = [
  "What's emerging in Beauty this week?",
  "Compare Cultural Dance Reels vs Romantic Vows",
  "Which creators are activating Glass Skin Routine?",
];

export default function McpPage() {
  const { workspace_id: workspaceId } = useCurrentUser();
  const [mcpKey, setMcpKey] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<"idle" | "testing" | "ok" | "fail">("idle");

  const endpointUrl = `${API_BASE_URL || (typeof window !== "undefined" ? window.location.origin : "")}/api/v1`;

  const generateKey = async () => {
    setGenerating(true);
    setError(null);
    try {
      const result = await api.createApiKey({ name: "MCP connector", is_mcp_key: true });
      setMcpKey(result.key);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setGenerating(false);
    }
  };

  const testConnection = async () => {
    if (!mcpKey || !workspaceId) return;
    setTestResult("testing");
    try {
      await api.testMcpConnection(workspaceId, mcpKey);
      setTestResult("ok");
    } catch {
      setTestResult("fail");
    }
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-3xl space-y-6 px-4 py-6">
        <PageHeader
          icon={Plug}
          title="MCP Connector"
          subtitle="MCP (Model Context Protocol) lets you connect TrendPulse's trend data directly to Claude, ChatGPT, or any MCP-compatible tool, so you can ask trend questions from wherever you already work — without opening TrendPulse."
        />

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="mb-2 text-sm font-medium">Your MCP key</div>
          {mcpKey ? (
            <code className="block break-all rounded-md bg-background px-3 py-2 text-xs">{mcpKey}</code>
          ) : (
            <Button size="sm" disabled={generating} onClick={generateKey}>
              {generating ? "Generating…" : "Generate MCP key"}
            </Button>
          )}
          {error && <p className="mt-2 text-xs text-destructive">{error}</p>}
        </div>

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="mb-2 text-sm font-medium">Endpoint</div>
          <code className="block break-all rounded-md bg-background px-3 py-2 text-xs text-muted-foreground">
            {endpointUrl}
          </code>
          <div className="mt-3 flex items-center gap-2">
            <Button size="sm" variant="outline" disabled={!mcpKey || testResult === "testing"} onClick={testConnection}>
              {testResult === "testing" ? "Testing…" : "Test connection"}
            </Button>
            {testResult === "ok" && <span className="text-xs text-[var(--stage-emerging)]">Connected</span>}
            {testResult === "fail" && <span className="text-xs text-destructive">Couldn&apos;t connect — check the key</span>}
          </div>
        </div>

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="mb-3 text-sm font-medium">Setup</div>
          <div className="space-y-4 text-xs text-muted-foreground">
            <div>
              <div className="mb-1 font-medium text-foreground">Claude Desktop</div>
              <p>Settings → Connectors → Add custom connector → paste the endpoint and key above.</p>
            </div>
            <div>
              <div className="mb-1 font-medium text-foreground">ChatGPT (custom GPT)</div>
              <p>Create a GPT → Configure → Actions → Add action → import the endpoint as an API action, with the key as a Bearer token.</p>
            </div>
            <div>
              <div className="mb-1 font-medium text-foreground">Other MCP-compatible tools</div>
              <p>Point the tool at the endpoint above with an Authorization: Bearer header set to your MCP key.</p>
            </div>
          </div>
        </div>

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="mb-2 text-sm font-medium">Try asking</div>
          <ul className="space-y-1 text-xs text-muted-foreground">
            {SAMPLE_QUERIES.map((q) => (
              <li key={q}>&ldquo;{q}&rdquo;</li>
            ))}
          </ul>
        </div>
      </div>
    </AppShell>
  );
}
