"use client";

import { CATEGORIES } from "@/lib/taxonomy";
import { cn } from "@/lib/utils";

interface CategoryChipsProps {
  unlockedCategories: string[];
  activeCategory: string | null;
  onSelect: (category: string | null) => void;
}

// Rendered as terminal tabs (design.md), not pill buttons — the active category scopes every
// query in the conversation. Locked categories stay visible but dimmed with no click action,
// per spec: "not hidden, visible but inaccessible."
export function CategoryChips({ unlockedCategories, activeCategory, onSelect }: CategoryChipsProps) {
  return (
    <div className="flex flex-wrap gap-1.5 px-4 py-3 border-b border-border">
      {CATEGORIES.map((category) => {
        const unlocked = unlockedCategories.includes(category);
        const active = activeCategory === category;
        return (
          <button
            key={category}
            disabled={!unlocked}
            onClick={() => onSelect(active ? null : category)}
            className={cn(
              "rounded-md border px-2.5 py-1 text-xs transition-colors",
              unlocked
                ? active
                  ? "border-primary bg-primary/15 text-foreground"
                  : "border-border text-muted-foreground hover:text-foreground hover:border-foreground/30"
                : "border-border/50 text-muted-foreground/40 cursor-not-allowed"
            )}
            title={unlocked ? undefined : "Not included in your plan — upgrade to unlock"}
          >
            {category}
          </button>
        );
      })}
    </div>
  );
}
