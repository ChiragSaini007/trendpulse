"""Intent classification — per the Intent Classification table in TrendPulse_Build_Prompt_v2.md."""

import json

from app.config import settings
from app.services.embeddings import get_openai

INTENT_TYPES = ["metric", "semantic", "specific_lookup", "comparison", "creator", "ambiguous"]

CLASSIFIER_PROMPT = """Classify the user's query into exactly one intent type for a social
trends intelligence platform:

- metric: asks to rank/filter/sort trends by a numeric field (e.g. "highest WoW growth",
  "most posts this week").
- semantic: a fuzzy conceptual question needing semantic search (e.g. "what's trending in
  eco-friendly skincare").
- specific_lookup: names one specific trend and wants detail on it (e.g. "tell me about
  Glass Skin").
- comparison: asks to compare two or more named trends.
- creator: asks which creators are activating a given trend.
- ambiguous: too vague to retrieve against (e.g. "what's trending?" with no category,
  concept, or trend named).

Also extract any trend names explicitly mentioned (for specific_lookup/comparison/creator).

Return JSON: {"intent": "", "trend_names_mentioned": []}"""


async def classify_intent(query: str) -> dict:
    client = get_openai()
    response = await client.chat.completions.create(
        model=settings.classifier_model,
        messages=[
            {"role": "system", "content": CLASSIFIER_PROMPT},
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

    intent = parsed.get("intent")
    if intent not in INTENT_TYPES:
        intent = "semantic"

    return {
        "intent": intent,
        "trend_names_mentioned": parsed.get("trend_names_mentioned") or [],
    }
