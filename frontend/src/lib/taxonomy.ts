// Mirrors backend/app/models/taxonomy.py — the 7 TrendPulse categories and lifecycle colors.

export const CATEGORIES = [
  "Beauty & Personal Care",
  "Fashion",
  "Food & Nutrition",
  "Home & Decor",
  "Health & Wellness",
  "Travel",
  "Entertainment & Lifestyle",
] as const;

export type Category = (typeof CATEGORIES)[number];

export const LIFECYCLE_COLORS: Record<string, string> = {
  Emerging: "var(--stage-emerging)",
  Accelerating: "var(--stage-accelerating)",
  Peak: "var(--stage-peak)",
  Decelerating: "var(--stage-decelerating)",
  Stable: "var(--stage-stable)",
  // Source data carries a "Dormant" stage not in the original 5-stage spec — see tech.md.
  Dormant: "var(--stage-stable)",
};
