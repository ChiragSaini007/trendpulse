"use client";

import { useState } from "react";
import { formatCompact } from "@/lib/tiers";

interface DailyBarChartProps {
  data: { date: string; value: number }[];
  color: string; // single series -> one hue, no legend needed (dataviz skill: sequential = one hue)
  label: string;
}

// Plain SVG bar chart, no charting library — 30 daily points, single series, matches the
// dense/hairline-bordered aesthetic rather than a generic chart-library look (design.md's
// critique of Brandwatch/Talkwalker's default-charting-library visuals).
export function DailyBarChart({ data, color, label }: DailyBarChartProps) {
  const [hovered, setHovered] = useState<number | null>(null);
  const max = Math.max(1, ...data.map((d) => d.value));

  return (
    <div>
      <div className="mb-2 flex items-baseline justify-between">
        <span className="text-xs text-muted-foreground">{label}</span>
        {hovered !== null && data[hovered] && (
          <span className="tabular-nums text-xs text-foreground">
            {new Date(data[hovered].date).toLocaleDateString(undefined, { month: "short", day: "numeric" })} ·{" "}
            {formatCompact(data[hovered].value)}
          </span>
        )}
      </div>
      <div className="flex h-16 items-end gap-[2px]" onMouseLeave={() => setHovered(null)}>
        {data.length === 0 && (
          <span className="text-xs text-muted-foreground">No activity yet — start a chat to see usage here.</span>
        )}
        {data.map((d, i) => (
          <div
            key={d.date}
            onMouseEnter={() => setHovered(i)}
            className="min-w-[3px] flex-1 cursor-default rounded-t-sm transition-opacity"
            style={{
              height: `${Math.max(2, (d.value / max) * 100)}%`,
              backgroundColor: color,
              opacity: hovered === null || hovered === i ? 1 : 0.35,
            }}
          />
        ))}
      </div>
    </div>
  );
}
