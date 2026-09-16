"""Intent classification — per the Intent Classification table in TrendPulse_Build_Prompt_v2.md.

Extended past the original spec after a live eval (eval.md) found real gaps:
- `report_request` intent — recognizes report/PDF/export-style requests so chat.py can redirect
  to the Reports section instead of silently treating them as ambiguous.
- `metric_field` — the classifier already has to reason about *which* numeric field a "metric"
  query means to pick that intent in the first place; returning it directly replaces chat.py's
  old brittle substring match (`METRIC_SORT_FIELD_MAP`), which silently defaulted to the wrong
  field for phrasings like "by post count" that didn't happen to contain its hardcoded substrings.
- `conversation_history` param — classification previously saw only the current message, so a
  follow-up like "what about creators for that?" could never resolve "that". Passing prior turns
  in lets the classifier itself resolve references, the same way `stream_chat_answer` already
  does for the final answer.
"""

import json

from app.config import settings
from app.services.embeddings import get_openai

INTENT_TYPES = ["metric", "semantic", "specific_lookup", "comparison", "creator", "ambiguous", "report_request"]
METRIC_FIELDS = ["post_count", "unique_creators", "velocity_volume_WoW", "velocity_engagement_WoW"]

CLASSIFIER_PROMPT = """Classify the user's query into exactly one intent type for a social
trends intelligence platform. If prior conversation turns are included before the latest user
message, use them to resolve references like "that", "those creators", or "it" in the latest
message — classify the latest message's real intent given that context, not "ambiguous" just
because the latest message alone has no named entity.

- metric: asks to rank/filter/sort trends by a numeric field (e.g. "highest WoW growth",
  "most posts this week", "top trends by post count"). Also set "metric_field" to exactly one of:
  post_count, unique_creators, velocity_volume_WoW, velocity_engagement_WoW — pick whichever the
  query is actually asking to sort/rank by (e.g. "by post count" -> post_count, "fastest growing"
  or "highest WoW growth" -> velocity_volume_WoW, "most creators" -> unique_creators).
- semantic: a fuzzy conceptual question needing semantic search (e.g. "what's trending in
  eco-friendly skincare").
- specific_lookup: names one specific trend (directly, or via context from prior turns) and
  wants detail on it (e.g. "tell me about Glass Skin").
- comparison: asks to compare two or more named trends.
- creator: asks which creators are activating one or more named trends (a trend name can come
  from context, e.g. "creators for that" after a trend was just discussed).
- report_request: asks to generate/create/build a report, PDF, deck, export, or something to
  share with a team/leadership (e.g. "can you generate a report on this", "I need a PDF for my
  team", "make me a deck on Fashion trends") — this is about the product's Reports feature, not
  a question chat should try to answer directly.
- ambiguous: genuinely too vague to retrieve against even with conversation context — no
  category, concept, or trend named or resolvable from context (e.g. "what's trending?" as the
  very first message, with no category, concept, or trend named).

Also extract any trend names explicitly mentioned or resolved from context (for
specific_lookup/comparison/creator) — include every distinct trend referenced, not just one.

Return JSON: {"intent": "", "trend_names_mentioned": [], "metric_field": null}"""


async def classify_intent(query: str, conversation_history: list[dict] | None = None) -> dict:
    client = get_openai()
    messages = [{"role": "system", "content": CLASSIFIER_PROMPT}]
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

    intent = parsed.get("intent")
    if intent not in INTENT_TYPES:
        intent = "semantic"

    metric_field = parsed.get("metric_field")
    if metric_field not in METRIC_FIELDS:
        metric_field = None

    return {
        "intent": intent,
        "trend_names_mentioned": parsed.get("trend_names_mentioned") or [],
        "metric_field": metric_field,
    }
