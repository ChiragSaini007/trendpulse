import { cn } from "@/lib/utils";
import { formatCompact } from "@/lib/tiers";

interface UsageMeterProps {
  label: string;
  used: number;
  limit: number | null; // null = unlimited
  formatValue?: (n: number) => string;
  hideLabel?: boolean;
}

export function UsageMeter({ label, used, limit, formatValue = formatCompact, hideLabel = false }: UsageMeterProps) {
  const pct = limit ? Math.min(100, (used / limit) * 100) : 0;
  const amber = pct >= 80;

  return (
    <div className="space-y-1">
      {!hideLabel && (
        <div className="flex items-baseline justify-between text-xs">
          <span className="text-muted-foreground">{label}</span>
          <span className="tabular-nums text-foreground">
            {formatValue(used)} {limit !== null ? `/ ${formatValue(limit)}` : "/ Unlimited"}
          </span>
        </div>
      )}
      {limit !== null && (
        <div className="h-1 w-full overflow-hidden rounded-sm bg-secondary">
          <div
            className={cn("h-full rounded-sm transition-all", amber ? "bg-[var(--warn)]" : "bg-primary")}
            style={{ width: `${pct}%` }}
          />
        </div>
      )}
    </div>
  );
}
