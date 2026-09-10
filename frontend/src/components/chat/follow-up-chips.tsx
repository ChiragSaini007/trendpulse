import type { FollowUpChip } from "@/lib/types";

export function FollowUpChips({ chips, onSelect }: { chips: FollowUpChip[]; onSelect: (query: string) => void }) {
  if (!chips.length) return null;
  return (
    <div className="mt-3 flex flex-wrap gap-2">
      {chips.map((chip, i) => (
        <button
          key={`${chip.label}-${i}`}
          onClick={() => onSelect(chip.query)}
          className="rounded-full border border-border px-3 py-1 text-xs text-muted-foreground transition-colors hover:border-primary/50 hover:text-foreground"
        >
          {chip.label}
        </button>
      ))}
    </div>
  );
}
