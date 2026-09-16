import type { LucideIcon } from "lucide-react";

export function PageHeader({
  icon: Icon,
  title,
  badge,
  subtitle,
}: {
  icon: LucideIcon;
  title: string;
  badge?: string;
  subtitle?: string;
}) {
  return (
    <div>
      <div className="flex items-center gap-2.5">
        <div className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <Icon className="size-4.5" />
        </div>
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        {badge && (
          <span className="rounded-full border border-border px-2 py-0.5 text-[10px] text-muted-foreground">
            {badge}
          </span>
        )}
      </div>
      {subtitle && <p className="mt-2 text-sm text-muted-foreground">{subtitle}</p>}
    </div>
  );
}
