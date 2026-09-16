"use client";

import { useState } from "react";
import { Users, FileText, TrendingUp, TrendingDown } from "lucide-react";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetDescription,
} from "@/components/ui/sheet";
import { LIFECYCLE_COLORS } from "@/lib/taxonomy";
import { formatCompact } from "@/lib/tiers";
import { API_BASE_URL } from "@/lib/api";
import type { TrendCardData } from "@/lib/types";

function LifecycleBadge({ stage }: { stage: string }) {
  const color = LIFECYCLE_COLORS[stage] ?? "var(--stage-stable)";
  return (
    <span
      className="rounded-full px-2 py-0.5 text-[11px] font-medium"
      style={{ color, backgroundColor: `color-mix(in oklab, ${color} 16%, transparent)` }}
    >
      {stage}
    </span>
  );
}

function VelocityBadge({ value }: { value: number | null }) {
  if (value === null || value === undefined) return null;
  const positive = value >= 0;
  const Icon = positive ? TrendingUp : TrendingDown;
  const color = positive ? "var(--stage-emerging)" : "var(--stage-decelerating)";
  return (
    <span
      className="absolute right-2 top-2 inline-flex items-center gap-1 rounded-md bg-background/85 px-2 py-1 text-sm font-bold tabular-nums backdrop-blur-sm"
      style={{ color }}
    >
      <Icon className="size-3.5" />
      {positive ? "+" : ""}
      {value.toFixed(1)}%
    </span>
  );
}

export function TrendCard({ trend }: { trend: TrendCardData }) {
  const [open, setOpen] = useState(false);

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className="w-full overflow-hidden rounded-lg border border-border bg-card text-left transition-colors hover:border-foreground/25"
      >
        <div className="relative">
          <img
            src={`${API_BASE_URL}/api/trends/${trend.trend_id}/image`}
            alt=""
            loading="lazy"
            className="h-24 w-full bg-muted object-cover"
          />
          <VelocityBadge value={trend.velocity_volume_WoW} />
        </div>
        <div className="px-3.5 py-3">
          <div className="flex items-center justify-between gap-2">
            <span className="truncate text-sm font-medium">{trend.trend_name}</span>
            <LifecycleBadge stage={trend.lifecycle_stage} />
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
            <span className="inline-flex items-center gap-1 tabular-nums">
              <FileText className="size-3" />
              {formatCompact(trend.post_count)} posts
            </span>
            <span className="inline-flex items-center gap-1 tabular-nums">
              <Users className="size-3" />
              {formatCompact(trend.unique_creators)} creators
            </span>
          </div>
          {trend.top_hook && (
            <p className="mt-2 truncate text-xs text-muted-foreground">&ldquo;{trend.top_hook}&rdquo;</p>
          )}
        </div>
      </button>

      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent className="overflow-y-auto">
          {/* No VelocityBadge here (unlike the compact card) — it would collide with the
              sheet's close button in the same corner, and WoW volume is already a labeled
              metric in the grid below. */}
          <img
            src={`${API_BASE_URL}/api/trends/${trend.trend_id}/image`}
            alt=""
            loading="lazy"
            className="h-40 w-full bg-muted object-cover"
          />
          <SheetHeader>
            <div className="flex items-center gap-2">
              <SheetTitle>{trend.trend_name}</SheetTitle>
              <LifecycleBadge stage={trend.lifecycle_stage} />
            </div>
            <SheetDescription>{trend.category ?? "Uncategorized"}</SheetDescription>
          </SheetHeader>

          <div className="grid grid-cols-2 gap-3 px-4">
            <Metric label="Post count" value={formatCompact(trend.post_count)} />
            <Metric label="Unique creators" value={formatCompact(trend.unique_creators)} />
            <Metric
              label="WoW volume"
              value={trend.velocity_volume_WoW !== null ? `${trend.velocity_volume_WoW.toFixed(1)}%` : "—"}
            />
            <Metric
              label="WoW engagement"
              value={trend.velocity_engagement_WoW !== null ? `${trend.velocity_engagement_WoW.toFixed(1)}%` : "—"}
            />
          </div>

          {trend.top_hook && (
            <div className="px-4">
              <div className="text-xs uppercase tracking-wide text-muted-foreground">Top hook</div>
              <p className="mt-1 text-sm">&ldquo;{trend.top_hook}&rdquo;</p>
            </div>
          )}

          {trend.top_creators.length > 0 && (
            <div className="px-4">
              <div className="text-xs uppercase tracking-wide text-muted-foreground">Top creators</div>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {trend.top_creators.map((handle) => (
                  <span key={handle} className="rounded-md border border-border px-2 py-0.5 text-xs">
                    {handle}
                  </span>
                ))}
              </div>
            </div>
          )}
        </SheetContent>
      </Sheet>
    </>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-border px-3 py-2">
      <div className="text-[11px] text-muted-foreground">{label}</div>
      <div className="tabular-nums text-sm font-medium">{value}</div>
    </div>
  );
}
