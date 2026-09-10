"""Maps the source CSV's raw `category` column (a micro-category, e.g. "Colour Cosmetics",
"Tea", "Automobile") onto one of TrendPulse's 7 sellable categories.

This mapping exists because the source CSV's `category` is not the same taxonomy as the
product's 7-category tier-gating system — see tech.md "CSV category taxonomy deviation" for
the full rationale. Categories with no reasonable commercial mapping (News, Politics,
Automobile, Animals, Books, Technology, Electronics — none of which appear in the product's
7-category list) are intentionally left unmapped: the trend is still ingested and retrievable,
but flagged `is_scoped = False` and excluded from category-gated chat/API access.

Extend this table as new raw categories appear in future weekly uploads. Any raw category not
found here falls through to `None` (unscoped) rather than a silent guess.
"""

RAW_CATEGORY_TO_TRENDPULSE = {
    # Beauty & Personal Care
    "Beauty": "Beauty & Personal Care",
    "Colour Cosmetics": "Beauty & Personal Care",
    "Skin Care": "Beauty & Personal Care",
    "Hair Care": "Beauty & Personal Care",
    "Lakme Salon": "Beauty & Personal Care",
    "Pro Beauty And UI": "Beauty & Personal Care",
    # Fashion
    "Fashion": "Fashion",
    # Food & Nutrition
    "Foods": "Food & Nutrition",
    "Food & Beverage": "Food & Nutrition",
    "Tea": "Food & Nutrition",
    # Home & Decor
    "Home & Hygiene": "Home & Decor",
    "Home & Living": "Home & Decor",
    # Health & Wellness
    "Sports": "Health & Wellness",
    "Self-Improvement": "Health & Wellness",
    # Travel
    "Travel": "Travel",
    # Entertainment & Lifestyle
    "Dance": "Entertainment & Lifestyle",
    "Music": "Entertainment & Lifestyle",
    "Comedy": "Entertainment & Lifestyle",
    "Culture": "Entertainment & Lifestyle",
    "Romance": "Entertainment & Lifestyle",
    "Religion & Spirituality": "Entertainment & Lifestyle",
    "Lifestyle": "Entertainment & Lifestyle",
    "People & Lifestyle": "Entertainment & Lifestyle",
    "Events": "Entertainment & Lifestyle",
    # Intentionally unmapped (out of the 7-category commercial scope):
    # "Automobile", "Politics", "Animals", "News", "Books", "Technology",
    # "Electronics", "Shopping"
}


def map_category(raw_category: str) -> tuple[str | None, bool]:
    """Returns (mapped_category, is_scoped)."""
    mapped = RAW_CATEGORY_TO_TRENDPULSE.get(raw_category.strip()) if raw_category else None
    return mapped, mapped is not None
