"""Query-time taxonomy mapping — client terminology to TrendPulse's 7 categories.
Prompt originally used verbatim from TrendPulse_Build_Prompt_v2.md; extended after a live eval
(eval.md) found that a follow-up like "what about creators for that?" could never resolve a
category, since this function only ever saw the current message. `conversation_history` lets the
model resolve references the same way the final chat answer already can."""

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

If prior conversation turns are included before the latest user query, use them to resolve
references in the latest query — e.g. if the previous turn discussed Beauty & Personal Care
trends and the latest query says "what about creators for that?", resolve the category to
Beauty & Personal Care rather than returning null just because the latest query alone doesn't
name a category.

Given this user query, identify:
- The most relevant category name (exact match from list above, or null if cross-category and
  not resolvable from context)
- The most relevant subcategory (or null)
- Any brand names mentioned that should be treated as category signals
- Rewrite the query in terms of the platform taxonomy for optimal retrieval

Return JSON: {"category": "", "subcategory": "", "brands": [], "rewritten_query": ""}"""


async def map_query_taxonomy(query: str, conversation_history: list[dict] | None = None) -> dict:
    client = get_openai()
    messages = [{"role": "system", "content": TAXONOMY_MAPPING_PROMPT}]
    if conversation_history:
        messages.extend(conversation_history)
    messages.append({"role": "user", "content": query})

    response = await client.chat.completions.create(
        model=settings.classifier_model,
        messages=messages,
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
