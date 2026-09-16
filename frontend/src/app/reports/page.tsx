"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Lock } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { api, type Report } from "@/lib/api";
import { useCurrentUser } from "@/lib/current-user-context";
import { CATEGORIES } from "@/lib/taxonomy";
import { cn } from "@/lib/utils";

const REPORTS_ENABLED_TIERS = new Set(["professional", "enterprise"]);
const LIFECYCLE_STAGES = ["Emerging", "Accelerating", "Peak", "Decelerating", "Stable", "Dormant"];
const FORMATS = ["document", "presentation"] as const;

interface WorkspaceBrand {
  tier: string;
  unlocked_categories: string[];
  extra_categories: string[];
  brand_name: string | null;
  brand_tagline: string | null;
  brand_tone: string | null;
}

export default function ReportsPage() {
  const { workspace_id: workspaceId } = useCurrentUser();
  const [workspace, setWorkspace] = useState<WorkspaceBrand | null>(null);
  const [reports, setReports] = useState<Report[]>([]);

  const [brandName, setBrandName] = useState("");
  const [brandTagline, setBrandTagline] = useState("");
  const [brandTone, setBrandTone] = useState("");
  const [savingBrand, setSavingBrand] = useState(false);

  const [categoryScope, setCategoryScope] = useState<string[]>([]);
  const [lifecycleScope, setLifecycleScope] = useState<string[]>([]);
  const [audience, setAudience] = useState("");
  const [toneOverride, setToneOverride] = useState("");
  const [format, setFormat] = useState<(typeof FORMATS)[number]>("document");
  const [title, setTitle] = useState("");
  const [generating, setGenerating] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    if (!workspaceId) return;
    api.getWorkspace(workspaceId).then((w) => {
      const ws = w as WorkspaceBrand;
      setWorkspace(ws);
      setBrandName(ws.brand_name ?? "");
      setBrandTagline(ws.brand_tagline ?? "");
      setBrandTone(ws.brand_tone ?? "");
    });
    api.listReports(workspaceId).then((r) => setReports(r.reports));
  };
  useEffect(load, [workspaceId]);

  // Poll any pending reports until they resolve — same poll-on-read pattern the backend uses,
  // just driven from the client since there's no push channel for report status.
  useEffect(() => {
    if (!workspaceId) return;
    const pending = reports.filter((r) => r.status === "pending");
    if (pending.length === 0) return;
    const interval = setInterval(() => {
      Promise.all(pending.map((r) => api.getReport(workspaceId, r.report_id))).then((updated) => {
        setReports((prev) => prev.map((r) => updated.find((u) => u.report_id === r.report_id) ?? r));
      });
    }, 4000);
    return () => clearInterval(interval);
  }, [workspaceId, reports]);

  const reportsEnabled = workspace !== null && REPORTS_ENABLED_TIERS.has(workspace.tier);
  const allowedCategories = workspace ? [...workspace.unlocked_categories, ...workspace.extra_categories] : [];

  const saveBrand = async () => {
    if (!workspaceId) return;
    setSavingBrand(true);
    try {
      await api.updateBrandGuideline(workspaceId, {
        brand_name: brandName.trim() || undefined,
        brand_tagline: brandTagline.trim() || undefined,
        brand_tone: brandTone.trim() || undefined,
      });
    } finally {
      setSavingBrand(false);
    }
  };

  const toggleCategory = (c: string) => {
    setCategoryScope((prev) => (prev.includes(c) ? prev.filter((x) => x !== c) : [...prev, c]));
  };
  const toggleLifecycle = (s: string) => {
    setLifecycleScope((prev) => (prev.includes(s) ? prev.filter((x) => x !== s) : [...prev, s]));
  };

  const requestGenerate = () => {
    if (categoryScope.length === 0) return;
    setError(null);
    setConfirming(true);
  };

  const cancelGenerate = () => setConfirming(false);

  const confirmGenerate = async () => {
    if (!workspaceId || categoryScope.length === 0) return;
    setGenerating(true);
    setError(null);
    try {
      await api.generateReport({
        title: title.trim() || undefined,
        category_scope: categoryScope,
        lifecycle_stage_scope: lifecycleScope,
        audience: audience.trim() || undefined,
        tone: toneOverride.trim() || undefined,
        format,
      });
      setTitle("");
      setCategoryScope([]);
      setLifecycleScope([]);
      setConfirming(false);
      load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setGenerating(false);
    }
  };

  if (!workspace) {
    return (
      <AppShell>
        <div className="p-6 text-sm text-muted-foreground">Just a moment…</div>
      </AppShell>
    );
  }

  return (
    <AppShell>
      <div className="mx-auto max-w-3xl space-y-6 px-4 py-6">
        <div className="flex items-center gap-2">
          <h1 className="text-lg font-semibold">Reports</h1>
          <span className="rounded-full border border-border px-2 py-0.5 text-[10px] text-muted-foreground">
            Professional &amp; Enterprise
          </span>
        </div>
        <p className="text-sm text-muted-foreground">
          Turn real trend data into a written report or slide deck — grounded by GPT-4o, rendered
          with Gamma. Each report consumes from this workspace&apos;s shared token budget, same as
          chat.
        </p>

        {!reportsEnabled && (
          <div className="rounded-lg border border-primary/40 bg-primary/10 p-4">
            <div className="text-sm font-medium">Reports aren&apos;t included in your plan</div>
            <p className="mt-1 text-xs text-muted-foreground">
              Report generation is available on the Professional and Enterprise plans.
            </p>
            <Link href="/billing">
              <Button size="sm" className="mt-3">
                View plans
              </Button>
            </Link>
          </div>
        )}

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="mb-1 text-sm font-medium">Brand guideline</div>
          <p className="mb-3 text-xs text-muted-foreground">
            Steers the written tone and picks the closest-matching Gamma theme for every report
            this workspace generates.
          </p>
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs text-muted-foreground">Brand name</label>
              <input
                value={brandName}
                onChange={(e) => setBrandName(e.target.value)}
                placeholder="e.g. Acme"
                disabled={!reportsEnabled}
                className="w-full rounded-md border border-border bg-transparent px-3 py-1.5 text-sm outline-none placeholder:text-muted-foreground focus:border-primary/50 disabled:opacity-50"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-muted-foreground">Tagline</label>
              <input
                value={brandTagline}
                onChange={(e) => setBrandTagline(e.target.value)}
                placeholder="optional"
                disabled={!reportsEnabled}
                className="w-full rounded-md border border-border bg-transparent px-3 py-1.5 text-sm outline-none placeholder:text-muted-foreground focus:border-primary/50 disabled:opacity-50"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-muted-foreground">Tone of voice</label>
              <input
                value={brandTone}
                onChange={(e) => setBrandTone(e.target.value)}
                placeholder="e.g. bold, professional"
                disabled={!reportsEnabled}
                className="w-full rounded-md border border-border bg-transparent px-3 py-1.5 text-sm outline-none placeholder:text-muted-foreground focus:border-primary/50 disabled:opacity-50"
              />
            </div>
          </div>
          <Button size="sm" variant="outline" className="mt-3" disabled={!reportsEnabled || savingBrand} onClick={saveBrand}>
            {savingBrand ? "Saving…" : "Save brand guideline"}
          </Button>
        </div>

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="mb-3 text-sm font-medium">Generate a report</div>

          <label className="mb-1 block text-xs text-muted-foreground">Categories</label>
          <div className="mb-3 flex flex-wrap gap-1.5">
            {CATEGORIES.map((c) => {
              const unlocked = allowedCategories.includes(c);
              const active = categoryScope.includes(c);
              return (
                <button
                  key={c}
                  disabled={!unlocked || !reportsEnabled}
                  onClick={() => toggleCategory(c)}
                  className={cn(
                    "flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs transition-colors",
                    unlocked
                      ? active
                        ? "border-primary bg-primary/15 text-foreground"
                        : "border-border text-foreground/80 hover:border-foreground/30 hover:text-foreground"
                      : "border-dashed border-border/70 text-muted-foreground/60 cursor-not-allowed"
                  )}
                  title={unlocked ? undefined : "Not included in your plan — upgrade to unlock"}
                >
                  {!unlocked && <Lock className="size-3" />}
                  {c}
                </button>
              );
            })}
          </div>

          <label className="mb-1 block text-xs text-muted-foreground">Lifecycle stage (optional)</label>
          <div className="mb-3 flex flex-wrap gap-1.5">
            {LIFECYCLE_STAGES.map((s) => (
              <button
                key={s}
                disabled={!reportsEnabled}
                onClick={() => toggleLifecycle(s)}
                className={cn(
                  "rounded-md border px-2.5 py-1 text-xs transition-colors",
                  lifecycleScope.includes(s)
                    ? "border-primary bg-primary/15 text-foreground"
                    : "border-border text-muted-foreground hover:text-foreground"
                )}
              >
                {s}
              </button>
            ))}
          </div>

          <div className="mb-3 grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs text-muted-foreground">Audience (optional)</label>
              <input
                value={audience}
                onChange={(e) => setAudience(e.target.value)}
                placeholder="e.g. leadership team"
                disabled={!reportsEnabled}
                className="w-full rounded-md border border-border bg-transparent px-3 py-1.5 text-sm outline-none placeholder:text-muted-foreground focus:border-primary/50 disabled:opacity-50"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-muted-foreground">Tone override (optional)</label>
              <input
                value={toneOverride}
                onChange={(e) => setToneOverride(e.target.value)}
                placeholder={brandTone || "uses brand tone"}
                disabled={!reportsEnabled}
                className="w-full rounded-md border border-border bg-transparent px-3 py-1.5 text-sm outline-none placeholder:text-muted-foreground focus:border-primary/50 disabled:opacity-50"
              />
            </div>
          </div>

          <label className="mb-1 block text-xs text-muted-foreground">Format</label>
          <div className="mb-3 flex gap-1.5">
            {FORMATS.map((f) => (
              <button
                key={f}
                disabled={!reportsEnabled}
                onClick={() => setFormat(f)}
                className={cn(
                  "rounded-md border px-2.5 py-1 text-xs capitalize transition-colors",
                  format === f
                    ? "border-primary bg-primary/15 text-foreground"
                    : "border-border text-muted-foreground hover:text-foreground"
                )}
              >
                {f}
              </button>
            ))}
          </div>

          <div className="mb-3">
            <label className="mb-1 block text-xs text-muted-foreground">Title (optional)</label>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="auto-generated if left blank"
              disabled={!reportsEnabled}
              className="w-full rounded-md border border-border bg-transparent px-3 py-1.5 text-sm outline-none placeholder:text-muted-foreground focus:border-primary/50 disabled:opacity-50"
            />
          </div>

          {error && <p className="mb-3 text-xs text-destructive">{error}</p>}

          {confirming ? (
            <div className="rounded-md border border-primary/40 bg-primary/10 p-3">
              <p className="text-xs text-foreground">
                Generate a {format} covering <strong>{categoryScope.join(", ")}</strong>
                {lifecycleScope.length > 0 ? ` (${lifecycleScope.join(", ")})` : ""}?
              </p>
              <p className="mt-1 text-[11px] text-muted-foreground">
                This uses real tokens from this workspace&apos;s shared budget and real Gamma
                credits — it can&apos;t be undone.
              </p>
              <div className="mt-3 flex gap-2">
                <Button size="sm" disabled={generating} onClick={confirmGenerate}>
                  {generating ? "Generating…" : "Confirm & generate"}
                </Button>
                <Button size="sm" variant="outline" disabled={generating} onClick={cancelGenerate}>
                  Cancel
                </Button>
              </div>
            </div>
          ) : (
            <Button size="sm" disabled={!reportsEnabled || categoryScope.length === 0} onClick={requestGenerate}>
              Generate report
            </Button>
          )}
        </div>

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="mb-3 text-sm font-medium">Report history</div>
          {reports.length === 0 && (
            <p className="text-xs text-muted-foreground">No reports yet — generate your first one above.</p>
          )}
          <div className="space-y-2">
            {reports.map((r) => (
              <div key={r.report_id} className="flex items-center justify-between rounded-lg border border-border px-3 py-2 text-sm">
                <div className="min-w-0">
                  <div className="truncate text-foreground">{r.title}</div>
                  <div className="mt-0.5 text-xs text-muted-foreground">
                    {r.format} · {new Date(r.created_at).toLocaleString()}
                    {r.status === "failed" && r.error ? ` · ${r.error}` : ""}
                  </div>
                </div>
                <div className="ml-3 flex shrink-0 items-center gap-2">
                  {r.status === "pending" && (
                    <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
                      <span className="size-3 animate-spin rounded-full border-2 border-current border-t-transparent" />
                      Generating…
                    </span>
                  )}
                  {r.status === "ready" && r.gamma_url && (
                    <a href={r.gamma_url} target="_blank" rel="noopener noreferrer">
                      <Button size="sm" variant="outline">
                        Open in Gamma
                      </Button>
                    </a>
                  )}
                  {r.status === "failed" && <span className="text-xs text-destructive">Failed</span>}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
