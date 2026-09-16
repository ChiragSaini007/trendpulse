"use client";

import { useEffect, useState } from "react";
import { Check, X, CreditCard } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { useCurrentUser } from "@/lib/current-user-context";
import { cn } from "@/lib/utils";

interface PlanFeatures {
  mcp: boolean;
  api_access: boolean;
  report_generation: boolean;
  multiplatform: boolean;
  google_trends: boolean;
}

interface PlanInfo {
  query_limit: number | null;
  token_budget: number;
  category_count: number;
  monthly_price: number;
  display: string;
  features: PlanFeatures;
  seat_limit: number | null;
}

const FEATURE_LABELS: { key: keyof PlanFeatures; label: string }[] = [
  { key: "mcp", label: "MCP" },
  { key: "api_access", label: "API access" },
  { key: "report_generation", label: "Generate Report" },
  { key: "google_trends", label: "Google Trends" },
  { key: "multiplatform", label: "Multiplatform (Reddit/Pinterest/YouTube)" },
];

interface BillingData {
  current_tier: string;
  current_plan: PlanInfo;
  plans: Record<string, PlanInfo>;
  invoices: { invoice_id: string; description: string; amount_inr: number; kind: string; status: string; created_at: string }[];
}

const TIER_ORDER = ["starter", "professional", "enterprise"];

function formatInr(amount: number) {
  return `₹${amount.toLocaleString("en-IN")}`;
}

export default function BillingPage() {
  const { workspace_id: workspaceId } = useCurrentUser();
  const [data, setData] = useState<BillingData | null>(null);
  const [upgrading, setUpgrading] = useState<string | null>(null);

  const load = () => {
    if (!workspaceId) return;
    api.getBilling(workspaceId).then((d) => setData(d as BillingData));
  };
  useEffect(load, [workspaceId]);

  const upgrade = async (tier: string) => {
    if (!workspaceId) return;
    setUpgrading(tier);
    try {
      await api.upgradePlan(workspaceId, { tier });
      load();
    } finally {
      setUpgrading(null);
    }
  };

  if (!data) {
    return (
      <AppShell>
        <div className="p-6 text-sm text-muted-foreground">Just a moment…</div>
      </AppShell>
    );
  }

  return (
    <AppShell>
      <div className="mx-auto max-w-3xl space-y-6 px-4 py-6">
        <PageHeader icon={CreditCard} title="Billing" />

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="text-xs text-muted-foreground">Current plan</div>
          <div className="mt-1 text-2xl font-bold capitalize" style={{ color: "var(--primary)" }}>
            {data.current_tier}
          </div>
          <div className="text-sm text-muted-foreground">{data.current_plan.display}</div>
          <p className="mt-2 text-[11px] text-muted-foreground">
            No payment gateway is connected yet — upgrades apply immediately and are recorded as
            paid invoices, without an actual charge.
          </p>
        </div>

        <div className="grid gap-3 sm:grid-cols-3">
          {TIER_ORDER.map((tier) => {
            const plan = data.plans[tier];
            const isCurrent = tier === data.current_tier;
            return (
              <div
                key={tier}
                className={cn(
                  "flex flex-col rounded-lg border bg-card p-4",
                  isCurrent ? "border-primary ring-1 ring-primary/30" : "border-border"
                )}
              >
                <div className="text-sm font-medium capitalize">{tier}</div>
                <div className="mt-1 text-xs text-muted-foreground">{plan.display}</div>
                <div className="mt-3 space-y-1 text-xs text-muted-foreground">
                  <div>{plan.query_limit ?? "Unlimited"} queries/mo</div>
                  <div>{(plan.token_budget / 1_000_000).toFixed(plan.token_budget % 1_000_000 ? 1 : 0)}M tokens/mo</div>
                  <div>{plan.category_count} categories</div>
                  <div>{plan.seat_limit ?? "Unlimited"} seats</div>
                </div>
                <div className="mt-3 space-y-1 border-t border-border pt-3 text-xs">
                  {FEATURE_LABELS.map((f) => {
                    const included = plan.features[f.key];
                    return (
                      <div
                        key={f.key}
                        className={cn("flex items-center gap-1.5", included ? "text-foreground/80" : "text-muted-foreground/50")}
                      >
                        {included ? (
                          <Check className="size-3.5 shrink-0 text-[var(--stage-emerging)]" />
                        ) : (
                          <X className="size-3.5 shrink-0" />
                        )}
                        {f.label}
                      </div>
                    );
                  })}
                </div>
                <Button
                  size="sm"
                  variant={isCurrent ? "outline" : "default"}
                  disabled={isCurrent || upgrading !== null}
                  className="mt-3"
                  onClick={() => upgrade(tier)}
                >
                  {isCurrent ? "Current plan" : upgrading === tier ? "Upgrading…" : "Upgrade"}
                </Button>
              </div>
            );
          })}
        </div>

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="text-sm font-medium">Custom Report</div>
          <p className="mt-1 text-xs text-muted-foreground">
            Need something beyond the standard categories — a different cadence, a bespoke
            format, or analysis outside your plan&apos;s scope? Reach out and we&apos;ll scope it
            with you directly.
          </p>
          <a href="mailto:chirag.saini@galleri5.com?subject=Custom%20Report%20Inquiry">
            <Button size="sm" variant="outline" className="mt-3">
              Reach out to us
            </Button>
          </a>
        </div>

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="mb-3 text-sm font-medium">Invoice history</div>
          {data.invoices.length === 0 && (
            <p className="text-xs text-muted-foreground">No invoices yet — they&apos;ll appear here after your first billing cycle.</p>
          )}
          <div className="space-y-2">
            {data.invoices.map((inv) => (
              <div key={inv.invoice_id} className="flex items-center justify-between text-xs">
                <div>
                  <span className="text-foreground">{inv.description}</span>
                  <span className="ml-2 text-muted-foreground">
                    {new Date(inv.created_at).toLocaleDateString()}
                  </span>
                </div>
                <span className="tabular-nums text-muted-foreground">{formatInr(inv.amount_inr)}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
