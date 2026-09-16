"use client";

import { useEffect, useState } from "react";
import { Activity } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { PageHeader } from "@/components/page-header";
import { UsageMeter } from "@/components/chat/usage-meter";
import { DailyBarChart } from "@/components/usage/daily-bar-chart";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { formatCompact } from "@/lib/tiers";
import { useCurrentUser } from "@/lib/current-user-context";

interface UsageData {
  tier: string;
  queries_used: number;
  query_limit: number | null;
  tokens_used: number;
  token_budget: number;
  token_top_up_balance: number;
  billing_cycle_reset_date: string;
  daily: { date: string; queries: number; tokens: number }[];
  top_queries: { query_text: string; total_tokens: number; timestamp: string }[];
  per_member: { user_id: string; email: string; role: string; queries_used_this_month: number; tokens_used_this_month: number }[] | null;
}

export default function UsagePage() {
  const { workspace_id: workspaceId } = useCurrentUser();
  const [data, setData] = useState<UsageData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [purchasing, setPurchasing] = useState<string | null>(null);

  const load = () => {
    if (!workspaceId) return;
    api
      .getUsage(workspaceId)
      .then((d) => setData(d as UsageData))
      .catch((e) => setError(e.message));
  };

  useEffect(load, [workspaceId]);

  const buyTopUp = async (pack: "500k" | "2m") => {
    if (!workspaceId) return;
    setPurchasing(pack);
    try {
      await api.purchaseTopUp(workspaceId, { pack });
      load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPurchasing(null);
    }
  };

  if (error) {
    return (
      <AppShell>
        <div className="p-6 text-sm text-destructive">{error}</div>
      </AppShell>
    );
  }
  if (!data) {
    return (
      <AppShell>
        <div className="p-6 text-sm text-muted-foreground">Just a moment…</div>
      </AppShell>
    );
  }

  return (
    <AppShell>
      <div className="mx-auto max-w-4xl space-y-6 px-4 py-6">
        <div className="flex items-center justify-between">
          <PageHeader icon={Activity} title="Usage" />
          <span className="text-xs text-muted-foreground">
            Resets {new Date(data.billing_cycle_reset_date).toLocaleDateString(undefined, { month: "long", day: "numeric" })}
          </span>
        </div>

        <div className="grid gap-6 rounded-lg border border-border bg-card px-6 py-6 sm:grid-cols-2">
          <div>
            <div className="text-3xl font-bold tabular-nums" style={{ color: "var(--stage-accelerating)" }}>
              {formatCompact(data.queries_used)}
              {data.query_limit !== null && (
                <span className="text-base font-medium text-muted-foreground"> / {formatCompact(data.query_limit)}</span>
              )}
            </div>
            <div className="mb-2 mt-0.5 text-xs text-muted-foreground">queries this month</div>
            <UsageMeter label="Queries this month" used={data.queries_used} limit={data.query_limit} hideLabel />
          </div>
          <div>
            <div className="text-3xl font-bold tabular-nums" style={{ color: "var(--stage-peak)" }}>
              {formatCompact(data.tokens_used)}
              <span className="text-base font-medium text-muted-foreground"> / {formatCompact(data.token_budget)}</span>
            </div>
            <div className="mb-2 mt-0.5 text-xs text-muted-foreground">tokens this month</div>
            <UsageMeter label="Tokens this month" used={data.tokens_used} limit={data.token_budget} hideLabel />
          </div>
        </div>

        <div className="grid gap-4 rounded-lg border border-border bg-card p-4 sm:grid-cols-2">
          <DailyBarChart
            label="Daily queries (30d)"
            color="var(--primary)"
            data={data.daily.map((d) => ({ date: d.date, value: d.queries }))}
          />
          <DailyBarChart
            label="Daily tokens (30d)"
            color="var(--stage-accelerating)"
            data={data.daily.map((d) => ({ date: d.date, value: d.tokens }))}
          />
        </div>

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="mb-3 flex items-center justify-between">
            <span className="text-sm font-medium">Token top-up</span>
            <span className="tabular-nums text-xs text-muted-foreground">
              Balance: {formatCompact(data.token_top_up_balance)}
            </span>
          </div>
          <div className="flex gap-2">
            <Button size="sm" variant="outline" disabled={purchasing !== null} onClick={() => buyTopUp("500k")}>
              {purchasing === "500k" ? "Purchasing…" : "500K tokens — ₹25,000"}
            </Button>
            <Button size="sm" variant="outline" disabled={purchasing !== null} onClick={() => buyTopUp("2m")}>
              {purchasing === "2m" ? "Purchasing…" : "2M tokens — ₹75,000"}
            </Button>
          </div>
        </div>

        {data.top_queries.length > 0 && (
          <div className="rounded-lg border border-border bg-card p-4">
            <div className="mb-3 text-sm font-medium">Top queries by token cost</div>
            <div className="space-y-1.5">
              {data.top_queries.map((q, i) => (
                <div key={i} className="flex items-center justify-between gap-3 text-xs">
                  <span className="truncate text-muted-foreground">{q.query_text}</span>
                  <span className="shrink-0 tabular-nums text-foreground">{formatCompact(q.total_tokens)}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {data.per_member && (
          <div className="rounded-lg border border-border bg-card p-4">
            <div className="mb-3 text-sm font-medium">Per-member usage</div>
            <div className="space-y-2">
              {data.per_member.map((m) => (
                <div key={m.user_id} className="flex items-center justify-between text-xs">
                  <div>
                    <span className="text-foreground">{m.email}</span>
                    <span className="ml-2 text-muted-foreground">{m.role}</span>
                  </div>
                  <span className="tabular-nums text-muted-foreground">
                    {m.queries_used_this_month} queries · {formatCompact(m.tokens_used_this_month)} tokens
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
