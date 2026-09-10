"""GPT-4o chat integration. System prompt used verbatim from
TrendPulse_Build_Prompt_v2.md — do not modify it; it is a documented product requirement.

Implementation note (documented in tech.md "Response composition"): the verbatim system prompt
tells GPT-4o to write follow-up suggestions inline as prose, which is unreliable to parse into
clickable UI chips. So the verbatim prompt drives the streamed, user-facing answer text exactly
as specified, and a second lightweight GPT-4o-mini call (extract_structured_response) turns the
finished answer into {so_what, follow_ups[]} for the UI after streaming completes. Trend cards
are never derived from GPT's text — they come directly from the hybrid_search retrieval so only
fields that actually exist in the CSV are ever rendered.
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
4. Be concise. Brand managers are busy. Get to the point.
5. If a query is ambiguous, ask one clarifying question before answering.
6. After every answer, offer 2-3 relevant follow-up questions as suggestions.
7. Present data as current and live. Do not reference refresh dates or
   data upload schedules.
8. If the data doesn't cover what is being asked, say so directly. Do not guess."""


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
