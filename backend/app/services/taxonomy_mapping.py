"""Query-time taxonomy mapping — client terminology to TrendPulse's 7 categories.
Prompt used verbatim from TrendPulse_Build_Prompt_v2.md."""

import json

from app.config import settings
from app.models.taxonomy import CATEGORIES
from app.services.embeddings import get_openai

TAXONOMY_MAPPING_PROMPT = """You are a query interpreter for a social trends platform covering these categories:
1. Beauty & Personal Care (Skin, Makeup, Hair, Fragrance, Men's Grooming, Bath & Body)
2. Fashion (Clothing, Footwear, Accessories, Innerwear, Jewellery)
3. Food & Nutrition (Beverages, Health Food, Recipes, Ingredients, Packaged Food)
4. Home & Decor (Furniture, Furnishings, Cleaning, Home Improvement)
5. Health & Wellness (Fitness, Mental Wellness, Supplements)
6. Travel (Destinations, Experiences, Hospitality)
7. Entertainment & Lifestyle (Cultural trends, Trending Audio, Content Formats)

Given this user query, identify:
- The most relevant category name (exact match from list above, or null if cross-category)
- The most relevant subcategory (or null)
- Any brand names mentioned that should be treated as category signals
- Rewrite the query in terms of the platform taxonomy for optimal retrieval

Return JSON: {"category": "", "subcategory": "", "brands": [], "rewritten_query": ""}"""


async def map_query_taxonomy(query: str) -> dict:
    client = get_openai()
    response = await client.chat.completions.create(
        model=settings.classifier_model,
        messages=[
            {"role": "system", "content": TAXONOMY_MAPPING_PROMPT},
            {"role": "user", "content": query},
        ],
        temperature=0,
        response_format={"type": "json_object"},
    )
    raw = response.choices[0].message.content or "{}"
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        parsed = {}

    category = parsed.get("category")
    if category not in CATEGORIES:
        category = None

    return {
        "category": category,
        "subcategory": parsed.get("subcategory") or None,
        "brands": parsed.get("brands") or [],
        "rewritten_query": parsed.get("rewritten_query") or query,
    }
