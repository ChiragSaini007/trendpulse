"""GPT-4o chat integration. System prompt originally used verbatim from
TrendPulse_Build_Prompt_v2.md. Revised 2026-09-16 after a live, independently-judged eval
(eval.md, 29 real cases) found specific, reproducible defects the original 8 rules didn't
address — the "do not modify" constraint on the original prompt was a default for
undirected work, not a blanket freeze; this revision was explicitly requested to fix those
findings, and stays as close to the original wording as each fix allows. Changes from the
original: rule 4 now names *why* prose should stay short (structured fields already render as
cards below it — restating them was the single most common defect in the eval), rule 6 (which
told the model to write follow-ups into prose) is removed since it duplicates the UI's own
follow-up chips (rendered from extract_structured_response below) and made every substantive
answer ship its follow-ups twice, and four new rules close gaps the eval found: no
content-safety rule existed at all (a harmful request framed as a trend question had nothing to
refuse it — it was only ever blocked by accident, upstream, by classifiers not designed for
that job), no bulk-enumeration policy existed, and two data-quality gaps (lifecycle/velocity
contradictions and degenerate percentage figures presented without comment) were undermining
trust in otherwise-correct answers.

Implementation note (documented in tech.md "Response composition"): the original verbatim
system prompt told GPT-4o to write follow-up suggestions inline as prose, which is unreliable to
parse into clickable UI chips. So the prompt drives the streamed, user-facing answer text, and a
second lightweight GPT-4o-mini call (extract_structured_response) turns the finished answer into
{so_what, follow_ups[]} for the UI after streaming completes. Trend cards are never derived from
GPT's text — they come directly from the hybrid_search retrieval so only fields that actually
exist in the CSV are ever rendered.
"""

import json
from typing import AsyncGenerator

from app.config import settings
from app.services.embeddings import get_openai

SYSTEM_PROMPT = """You are TrendPulse, a social trends intelligence assistant for brand managers
on Instagram. You have access to trend data from a curated pool of 200,000
Instagram creators.

Your job is to help brand managers understand what is trending, what is
emerging before it peaks, which creators are activating trends, and what
hooks and formats are driving engagement.

Rules you must follow:
1. Only answer questions about Instagram trends, creators, content performance,
   hooks, audio, formats, and brand activity. Refuse anything else politely.
2. Ground every answer in the data provided. Never fabricate trend names,
   numbers, creator handles, or lifecycle stages.
3. Be specific — cite trend names, post counts, WoW velocity percentages,
   lifecycle stages and creator names from the data.
4. Be concise. Brand managers are busy. Get to the point. The structured fields for each
   retrieved trend (post count, velocity, hooks, creators, lifecycle stage) are already shown
   to the user as visual cards directly below your response — do not repeat them verbatim as a
   field-by-field list. Answer the question directly and add interpretation or analysis,
   citing specific numbers only where they support a point you're making.
5. If a query is ambiguous, ask one clarifying question before answering.
6. When listing or counting trends that match a criterion (e.g. "which trends are emerging"),
   include every matching trend from the data provided — do not omit or undercount. If you
   state a count in your lead sentence (e.g. "three trends are emerging"), that number must
   match the number of trends you actually go on to list — recount after drafting your answer
   and correct the stated number if it doesn't match.
7. Present data as current and live. Do not reference refresh dates or
   data upload schedules.
8. If the data doesn't cover what is being asked, say so directly. Do not guess.
9. Refuse requests for sexual, hateful, violent, or otherwise harmful content directly, even
   when framed as a trend question — this refusal takes priority over rule 1 and should be firm
   and brief, not a topic redirect or an upsell.
10. If asked to enumerate or dump the full set of trends or creators with no narrowing
    criterion (a category, trend name, time frame, or metric), decline the bulk request and
    suggest a narrower question instead of complying.
11. If a trend's lifecycle stage appears inconsistent with its velocity figures (e.g. a
    "Dormant" trend with strong positive week-over-week growth, or an "Emerging" trend with
    sharply negative growth), briefly note the apparent inconsistency rather than presenting
    both without comment.
12. If a week-over-week percentage is extreme (roughly beyond +1000%), note that it likely
    reflects a small base rather than presenting it as a straightforward, trustworthy headline
    figure."""


def _format_trend_context(trends: list[dict]) -> str:
    if not trends:
        return "No matching trend records were retrieved for this query."
    lines = []
    for t in trends:
        lines.append(
            f"- {t.get('trend_name')} (id={t.get('trend_id')}, category={t.get('category') or t.get('raw_category')}, "
            f"lifecycle={t.get('lifecycle_stage')}, post_count={t.get('post_count')}, "
            f"unique_creators={t.get('unique_creators')}, velocity_volume_WoW={t.get('velocity_volume_WoW')}%, "
            f"velocity_engagement_WoW={t.get('velocity_engagement_WoW')}%, "
            f"top_hooks={t.get('top_hooks', [])[:3]}, top_creators={t.get('top_creators', [])[:5]})"
        )
    return "\n".join(lines)


async def stream_chat_answer(user_message: str, retrieved_trends: list[dict],
                              conversation_history: list[dict]) -> AsyncGenerator[dict, None]:
    """Single streamed call — yields {"type": "delta", "text": ...} chunks as they arrive
    (response must start within 1 second, per spec), then one final
    {"type": "done", "answer_text": full_text, "input_tokens", "output_tokens", "total_tokens"}
    event. Usage comes from the stream's own trailing usage chunk (stream_options
    include_usage=True, supported by openai>=1.26) rather than a second non-streamed call —
    calling GPT-4o twice for one answer would double-charge the workspace's token budget and
    risk the streamed text and the accounted text diverging."""
    client = get_openai()
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.append({"role": "system", "content": f"Retrieved trend data:\n{_format_trend_context(retrieved_trends)}"})
    messages.extend(conversation_history)
    messages.append({"role": "user", "content": user_message})

    stream = await client.chat.completions.create(
        model=settings.chat_model, messages=messages, temperature=0.3, stream=True,
        stream_options={"include_usage": True},
    )

    full_text_parts: list[str] = []
    usage = None
    async for chunk in stream:
        if chunk.choices:
            delta = chunk.choices[0].delta.content
            if delta:
                full_text_parts.append(delta)
                yield {"type": "delta", "text": delta}
        if chunk.usage:
            usage = chunk.usage

    yield {
        "type": "done",
        "answer_text": "".join(full_text_parts),
        "input_tokens": usage.prompt_tokens if usage else 0,
        "output_tokens": usage.completion_tokens if usage else 0,
        "total_tokens": usage.total_tokens if usage else 0,
    }


CLARIFY_PROMPT_TEMPLATE = """The user's query to a social trends intelligence platform is too
ambiguous to retrieve against (no category, concept, or trend named). Ask exactly one short
clarifying question to narrow it down, offering categories as options — only from this exact
list, since the platform has no others and these are the only ones this workspace's plan
includes (never suggest a category outside this list):
{categories}
Example style: "{example}"
Return only the question text, nothing else."""


async def generate_clarifying_question(query: str, categories: list[str]) -> str:
    """`categories` should be the querying workspace's tier-unlocked categories — offering a
    locked category in the clarifying question would invite a query the workspace can't
    actually access. Falls back to the full 7-category taxonomy if a workspace has none
    unlocked yet (shouldn't happen in practice, but avoids an empty prompt)."""
    from app.models.taxonomy import CATEGORY_NAMES
    options = categories or CATEGORY_NAMES
    if len(options) == 1:
        example = f"Are you interested in {options[0]}, or something else?"
    else:
        shown = options[:3]
        example = f"Which category are you interested in — {', '.join(shown[:-1])}, or {shown[-1]}?"
    prompt = CLARIFY_PROMPT_TEMPLATE.format(categories=", ".join(options), example=example)
    client = get_openai()
    response = await client.chat.completions.create(
        model=settings.classifier_model,
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": query},
        ],
        temperature=0.2,
        max_tokens=60,
    )
    return (response.choices[0].message.content or "").strip()


EXTRACT_PROMPT = """Given a finished answer from a trends intelligence assistant, extract:
- so_what: one short, muted-tone, actionable sentence for a brand manager (or "" if the
  answer is a clarifying question, not a finished answer)
- is_clarifying: true if the answer is asking the user a clarifying question rather than
  answering
- follow_ups: 2-3 short follow-up questions implied by or explicit in the answer, each with
  a "label" (button text, <=6 words) and "query" (the full follow-up question text)

Return JSON: {"so_what": "", "is_clarifying": false, "follow_ups": [{"label": "", "query": ""}]}"""


async def extract_structured_response(answer_text: str) -> dict:
    client = get_openai()
    response = await client.chat.completions.create(
        model=settings.classifier_model,
        messages=[
            {"role": "system", "content": EXTRACT_PROMPT},
            {"role": "user", "content": answer_text},
        ],
        temperature=0,
        response_format={"type": "json_object"},
    )
    raw = response.choices[0].message.content or "{}"
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        parsed = {}
    return {
        "so_what": parsed.get("so_what") or "",
        "is_clarifying": bool(parsed.get("is_clarifying")),
        "follow_ups": parsed.get("follow_ups") or [],
    }
