"""The 7 TrendPulse categories and their subcategories, per product.md."""

CATEGORIES = {
    "Beauty & Personal Care": ["Skin", "Makeup", "Hair", "Fragrance", "Men's Grooming", "Bath & Body"],
    "Fashion": ["Clothing", "Footwear", "Accessories", "Innerwear", "Jewellery"],
    "Food & Nutrition": ["Beverages", "Health Food", "Recipes", "Ingredients", "Packaged Food"],
    "Home & Decor": ["Furniture", "Furnishings", "Cleaning", "Home Improvement"],
    "Health & Wellness": ["Fitness", "Mental Wellness", "Supplements"],
    "Travel": ["Destinations", "Experiences", "Hospitality"],
    "Entertainment & Lifestyle": ["Cultural trends", "Trending Audio", "Content Formats"],
}

CATEGORY_NAMES = list(CATEGORIES.keys())

LIFECYCLE_STAGES = ["Emerging", "Accelerating", "Peak", "Decelerating", "Stable"]

LIFECYCLE_COLORS = {
    "Emerging": "#22C55E",
    "Accelerating": "#3B82F6",
    "Peak": "#F97316",
    "Decelerating": "#EF4444",
    "Stable": "#6B7280",
    # Source data also carries a "Dormant" stage not in the original 5-stage spec.
    # Mapped to the same visual treatment as Stable/decayed rather than inventing a new color.
    "Dormant": "#6B7280",
}

CREATOR_TIERS = ["nano", "micro", "mid", "macro", "mega"]
