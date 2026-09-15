"use client";

import Link from "next/link";
import { Lock } from "lucide-react";
import { CATEGORIES } from "@/lib/taxonomy";
import { cn } from "@/lib/utils";

interface CategoryChipsProps {
  unlockedCategories: string[];
  activeCategory: string | null;
  onSelect: (category: string | null) => void;
}

// Rendered as terminal tabs (design.md), not pill buttons — the active category scopes every
// query in the conversation. Locked categories stay visible but dimmed with no click action,
// per spec: "not hidden, visible but inaccessible" — signaled here with a dashed border and a
// lock icon rather than relying on opacity alone, which read as illegible/broken rather than
// intentionally locked.
export function CategoryChips({ unlockedCategories, activeCategory, onSelect }: CategoryChipsProps) {
  const hasLocked = CATEGORIES.some((c) => !unlockedCategories.includes(c));

  return (
    <div className="flex flex-wrap items-center gap-1.5 border-b border-border px-4 py-3">
      {CATEGORIES.map((category) => {
        const unlocked = unlockedCategories.includes(category);
        const active = activeCategory === category;
        return (
          <button
            key={category}
            disabled={!unlocked}
            onClick={() => onSelect(active ? null : category)}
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
            {category}
          </button>
        );
      })}
      {hasLocked && (
        <Link href="/billing" className="ml-1 text-xs text-primary hover:underline">
          Upgrade to unlock more →
        </Link>
      )}
    </div>
  );
}
