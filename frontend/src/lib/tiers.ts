// Mirrors backend/app/models/workspace.py TIER_LIMITS.
export const TIER_LIMITS = {
  starter: { queryLimit: 50, tokenBudget: 500_000, categoryCount: 2 },
  professional: { queryLimit: 150, tokenBudget: 2_000_000, categoryCount: 4 },
  enterprise: { queryLimit: null as number | null, tokenBudget: 10_000_000, categoryCount: 7 },
} as const;

export type Tier = keyof typeof TIER_LIMITS;

export function formatCompact(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(n % 1_000_000 === 0 ? 0 : 1)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(n % 1_000 === 0 ? 0 : 1)}K`;
  return `${n}`;
}
