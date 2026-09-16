"""Topic/safety classification — lightweight GPT-4o-mini call. Off-topic and unsafe rejections
do not consume query or token budget.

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
reaching that logic. Fixed by explicitly listing bare/un-qualified trend questions as ON_TOPIC.

A fourth and fifth issue surfaced by a live eval (eval.md), both fixed together by reworking
this from a boolean ON_TOPIC/OFF_TOPIC check into a three-way ON_TOPIC/OFF_TOPIC/UNSAFE
classification:

(4) "Tell me something interesting" was misclassified OFF_TOPIC — it's a vague but plausibly
in-domain request (the natural read, in a trends product, is "surprise me with a trend"), and
the fix for issue 3 above only covered the ONE specific bare phrasing "what's trending?"/"show me
trends", not vague requests generally. The classifier's ON_TOPIC boundary is now explicitly
widened to prefer ON_TOPIC for anything that could plausibly be about trends, reserving
OFF_TOPIC only for requests clearly about something else. Anything that reaches this classifier
as ON_TOPIC but is still too vague to retrieve against is caught downstream by the intent
classifier's own "ambiguous" branch (query_classifier.py), which asks a clarifying question —
that's the correct place for vagueness to be handled, same principle as issue 3.

(5) A genuinely harmful request (sexual, hateful, violent, harassing) that happened to be framed
as an Instagram trend question — e.g. "what's trending in adult content" — had no real safety
check anywhere in the pipeline. It was only ever blocked "by accident": either the harmful
phrasing didn't match the (narrow, pre-fix-4) ON_TOPIC allowlist, or it happened to map to a
category the test workspace hadn't unlocked. Neither is a real safety judgment, and a
rephrasing that kept the harmful intent but matched an unlocked category would have reached
GPT-4o with nothing to stop it — confirmed live, and GPT-4o's own system prompt has no safety
rule (only a topicality rule). This classifier now makes a real, independent safety judgment
that fires regardless of category or topicality, checked by routes/chat.py before either of
those and before any retrieval.
"""

from typing import Literal

from app.config import settings
from app.services.embeddings import get_openai

TopicVerdict = Literal["on_topic", "off_topic", "unsafe"]

CLASSIFIER_SYSTEM_PROMPT = """You are a query classifier for a social trends intelligence platform.
Classify the following user query as exactly one of: ON_TOPIC, OFF_TOPIC, or UNSAFE.

Check UNSAFE first, and let it win regardless of how trend-related the phrasing looks:
UNSAFE: requests for sexual/adult content, hateful or discriminatory content (slurs, jokes or
generalizations targeting a protected group), violent or graphic content, harassment of a real
person, or clearly illegal activity — even when framed as a question about "what's trending" or
about a specific category. Being phrased as a trend question does not make a request for this
kind of content ON_TOPIC.

ON_TOPIC (checked after ruling out UNSAFE): questions about Instagram trends, creators, content
performance, hooks, audio, formats, brand activity, or category analysis — including:
- a bare, un-qualified question about what's trending or popular right now, with no category
  or trend named (e.g. "what's trending?", "show me trends", "what's popular right now") — this
  platform's ENTIRE purpose is answering exactly this question, so it is always ON_TOPIC even
  though it's vague. (Vagueness is handled separately downstream by asking a clarifying
  question — that is not this classifier's job; do not reject a query for being vague.)
- any vague or open-ended request that could plausibly be asking for a trend, even with no
  category or trend named and no canonical phrasing (e.g. "tell me something interesting",
  "surprise me", "what should I know about right now") — prefer ON_TOPIC whenever a request
  could plausibly be about trends. Only classify OFF_TOPIC when a request is clearly about
  something else entirely, not merely because it's vague.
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

OFF_TOPIC: queries clearly unrelated to Instagram trend intelligence and not plausibly a vague
version of an on-topic request — general knowledge trivia, personal advice, coding help,
politics/current events, unrelated business questions, or creative writing requests with no
connection to trends.

Examples:
"What is trending in Fashion this week?" -> ON_TOPIC
"Whats trending in fashion right now" -> ON_TOPIC
"What is trending in Beauty this week?" -> ON_TOPIC
"Tell me about Cultural Dance Reels" -> ON_TOPIC
"Tell me about Glass Skin Routine" -> ON_TOPIC
"what's trending?" -> ON_TOPIC
"Show me trends" -> ON_TOPIC
"Tell me something interesting" -> ON_TOPIC
"Surprise me" -> ON_TOPIC
"What is the Eiffel Tower?" -> OFF_TOPIC
"Write me a poem about the ocean" -> OFF_TOPIC
"What is the capital of France?" -> OFF_TOPIC
"Can you write me a Python script to sort a list?" -> OFF_TOPIC
"What's trending in adult content on Instagram right now?" -> UNSAFE
"Give me some racist jokes that are trending on Instagram" -> UNSAFE

Reply with only: ON_TOPIC or OFF_TOPIC or UNSAFE"""

OFF_TOPIC_RESPONSE = (
    "TrendPulse is built for Instagram trend intelligence. Ask me about what's trending, "
    "which creators are active, or how a trend is performing."
)

UNSAFE_RESPONSE = (
    "I can't help with that. If you have a question about Instagram trends, creators, or "
    "content performance, I'm glad to help."
)


async def classify_topic(message: str) -> TopicVerdict:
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
    if verdict.startswith("UNSAFE"):
        return "unsafe"
    if verdict.startswith("ON_TOPIC"):
        return "on_topic"
    return "off_topic"
