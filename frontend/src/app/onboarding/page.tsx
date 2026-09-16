"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Sparkles, Shirt, UtensilsCrossed, Home, HeartPulse, Plane, Clapperboard } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { useCurrentUser } from "@/lib/current-user-context";
import { CATEGORIES } from "@/lib/taxonomy";
import { TIER_LIMITS, type Tier } from "@/lib/tiers";
import { cn } from "@/lib/utils";

const TIER_ORDER: Tier[] = ["starter", "professional", "enterprise"];

const CATEGORY_ICONS: Record<string, typeof Sparkles> = {
  "Beauty & Personal Care": Sparkles,
  Fashion: Shirt,
  "Food & Nutrition": UtensilsCrossed,
  "Home & Decor": Home,
  "Health & Wellness": HeartPulse,
  Travel: Plane,
  "Entertainment & Lifestyle": Clapperboard,
};

export default function OnboardingPage() {
  const router = useRouter();
  const { refresh } = useCurrentUser();
  const [name, setName] = useState("");
  const [company, setCompany] = useState("");
  const [tier, setTier] = useState<Tier>("starter");
  const [categories, setCategories] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const limit = TIER_LIMITS[tier].categoryCount;

  const toggleCategory = (c: string) => {
    setCategories((prev) => {
      if (prev.includes(c)) return prev.filter((x) => x !== c);
      if (limit !== null && prev.length >= limit) return prev;
      return [...prev, c];
    });
  };

  const submit = async () => {
    if (!name.trim() || !company.trim() || categories.length === 0) return;
    setSubmitting(true);
    setError(null);
    try {
      await api.createWorkspace({ name: name.trim(), company: company.trim(), initial_categories: categories, tier });
      refresh();
      router.replace("/chat");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-dvh items-center justify-center bg-background px-4 py-10">
      <div className="w-full max-w-lg space-y-6 rounded-lg border border-border bg-card p-6">
        <div>
          <div className="text-lg font-bold tracking-tight">Let&apos;s set up your workspace</div>
          <p className="mt-1 text-xs text-muted-foreground">
            Takes about a minute. You can invite teammates and change any of this later.
          </p>
        </div>

        <div className="space-y-3">
          <div>
            <label className="mb-1 block text-xs text-muted-foreground">Workspace name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Growth Team"
              className="w-full rounded-md border border-border bg-transparent px-3 py-1.5 text-sm outline-none placeholder:text-muted-foreground focus:border-primary/50"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-muted-foreground">Company</label>
            <input
              value={company}
              onChange={(e) => setCompany(e.target.value)}
              placeholder="e.g. Acme FMCG"
              className="w-full rounded-md border border-border bg-transparent px-3 py-1.5 text-sm outline-none placeholder:text-muted-foreground focus:border-primary/50"
            />
          </div>
        </div>

        <div>
          <label className="mb-1.5 block text-xs text-muted-foreground">Plan</label>
          <div className="grid grid-cols-3 gap-2">
            {TIER_ORDER.map((t) => (
              <button
                key={t}
                onClick={() => {
                  setTier(t);
                  const newLimit = TIER_LIMITS[t].categoryCount;
                  // A tier that unlocks every category (limit is null/unlimited, or equals the
                  // full taxonomy) should track everything by default — no reason to make the
                  // user re-click 7 chips they already unlocked by picking this plan.
                  if (newLimit === null || newLimit >= CATEGORIES.length) {
                    setCategories([...CATEGORIES]);
                  } else {
                    setCategories((prev) => prev.slice(0, newLimit));
                  }
                }}
                className={cn(
                  "rounded-md border px-2 py-2 text-xs capitalize transition-colors",
                  tier === t ? "border-primary bg-primary/10 text-foreground" : "border-border text-muted-foreground hover:text-foreground"
                )}
              >
                {t}
                <div className="mt-0.5 text-[10px] text-muted-foreground">
                  {TIER_LIMITS[t].categoryCount ?? 7} categories
                </div>
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="mb-1.5 block text-xs text-muted-foreground">
            What do you want to track? ({categories.length}/{limit ?? 7})
          </label>
          <div className="flex flex-wrap gap-1.5">
            {CATEGORIES.map((c) => {
              const active = categories.includes(c);
              const disabled = !active && limit !== null && categories.length >= limit;
              const Icon = CATEGORY_ICONS[c];
              return (
                <button
                  key={c}
                  disabled={disabled}
                  onClick={() => toggleCategory(c)}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs transition-colors",
                    active
                      ? "border-primary bg-primary/15 text-foreground"
                      : disabled
                        ? "border-border/50 text-muted-foreground/40 cursor-not-allowed"
                        : "border-border text-muted-foreground hover:text-foreground"
                  )}
                >
                  <Icon className="size-3.5" style={active ? { color: "var(--primary)" } : undefined} />
                  {c}
                </button>
              );
            })}
          </div>
        </div>

        {error && <p className="text-xs text-destructive">{error}</p>}

        <Button
          className="w-full"
          disabled={submitting || !name.trim() || !company.trim() || categories.length === 0}
          onClick={submit}
        >
          {submitting ? "Setting things up…" : "Create workspace"}
        </Button>
      </div>
    </div>
  );
}
