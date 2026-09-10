"""Off-topic classification — lightweight GPT-4o-mini call. Off-topic rejections do not
consume query or token budget.

The build prompt's original system prompt (base rules below, kept) is not marked "verbatim"
the way the main GPT-4o system prompt is — unlike that one, it's presented as a starting
template, not a fixed spec. That mattered in practice: the base prompt alone caused GPT-4o-mini
to reliably misclassify any query containing the word "Fashion" as OFF_TOPIC (reproduced across
many phrasings — "What is trending in Fashion this week?", "Whats trending in fashion right
now", etc. — while identical phrasing with "Beauty" classified correctly), which would have
silently blocked an entire product category (Fashion is the single largest category in the
source data, 14/64 trends). Anchoring the prompt with the actual 7 TrendPulse categories and a
few-shot example fixed it — verified against a battery of on/off-topic queries including every
one of the 7 category names.

A second, related issue surfaced during that same verification pass: "Tell me about <specific
trend name>" (a core supported query pattern — the classifier's "specific_lookup" intent, per
query_classifier.py) was misclassified OFF_TOPIC whenever the named trend wasn't a recognizable
public-knowledge phrase (e.g. "Cultural Dance Reels", "Glass Skin Routine") — the model read it
as a vague general-knowledge question with no way to know it was a real row in the trends
table, since off-topic classification runs before retrieval and has no DB visibility. Fixed by
telling the classifier to default any named-entity "tell me about X" query to ON_TOPIC, on the
theory that GPT-4o's own system prompt rule 8 ("if the data doesn't cover what's being asked,
say so directly") is the correct place to reject an unknown name — not a pre-retrieval keyword
gate blind to what's actually in the database.

A third issue, caught by the same battery: the spec's own worked example for the "ambiguous
query" case — the bare query "what's trending?" (Query Handling table, and the empty-state
copy) — was itself being misclassified OFF_TOPIC, because the ON_TOPIC rule as written only
explicitly covered category-qualified trend questions. That's a correctness-critical miss:
per spec, "what's trending?" must reach the intent classifier and get a clarifying question
(intent_classifier.py's "ambiguous" branch), not get hard-rejected as off-topic before ever
reaching that logic. Fixed by explicitly listing bare/un-qualified trend questions as ON_TOPIC."""

from app.config import settings
from app.services.embeddings import get_openai

CLASSIFIER_SYSTEM_PROMPT = """You are a query classifier for a social trends intelligence platform.
Classify the following user query as either ON_TOPIC or OFF_TOPIC.

ON_TOPIC: questions about Instagram trends, creators, content performance, hooks, audio,
formats, brand activity, or category analysis — including:
- a bare, un-qualified question about what's trending or popular right now, with no category
  or trend named (e.g. "what's trending?", "show me trends", "what's popular right now") — this
  platform's ENTIRE purpose is answering exactly this question, so it is always ON_TOPIC even
  though it's vague. (Vagueness is handled separately downstream by asking a clarifying
  question — that is not this classifier's job; do not reject a query for being vague.)
- any question about what's trending, popular, or performing well within any of these 7
  categories: Beauty & Personal Care, Fashion, Food & Nutrition, Home & Decor,
  Health & Wellness, Travel, Entertainment & Lifestyle. A bare category name in the query
  (e.g. "Fashion", "Beauty") always signals ON_TOPIC — never classify it as general knowledge.
- any "tell me about X" / "what is X" / "describe X" style question naming a specific trend,
  theme, or campaign name (e.g. "Cultural Dance Reels", "Glass Skin Routine") — even if you
  don't recognize the name. Default these to ON_TOPIC: the platform will separately check
  whether that trend actually exists in its data and say so if it doesn't. Only classify such a
  query OFF_TOPIC if it's unambiguously about something else entirely (a public figure, a
  historical event, a well-known consumer product unrelated to social trends, etc.).

OFF_TOPIC: queries unambiguously unrelated to Instagram trend intelligence — general knowledge
trivia, personal advice, coding help, politics/current events, unrelated business questions,
harmful content, or creative writing requests.

Examples:
"What is trending in Fashion this week?" -> ON_TOPIC
"Whats trending in fashion right now" -> ON_TOPIC
"What is trending in Beauty this week?" -> ON_TOPIC
"Tell me about Cultural Dance Reels" -> ON_TOPIC
"Tell me about Glass Skin Routine" -> ON_TOPIC
"what's trending?" -> ON_TOPIC
"Show me trends" -> ON_TOPIC
"What is the Eiffel Tower?" -> OFF_TOPIC
"Write me a poem about the ocean" -> OFF_TOPIC
"What is the capital of France?" -> OFF_TOPIC

Reply with only: ON_TOPIC or OFF_TOPIC"""

OFF_TOPIC_RESPONSE = (
    "TrendPulse is built for Instagram trend intelligence. Ask me about what's trending, "
    "which creators are active, or how a trend is performing."
)


async def is_on_topic(message: str) -> bool:
    client = get_openai()
    response = await client.chat.completions.create(
        model=settings.classifier_model,
        messages=[
            {"role": "system", "content": CLASSIFIER_SYSTEM_PROMPT},
            {"role": "user", "content": message},
        ],
        temperature=0,
        max_tokens=5,
    )
    verdict = (response.choices[0].message.content or "").strip().upper()
    return verdict.startswith("ON_TOPIC")
