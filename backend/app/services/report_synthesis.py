"""GPT-4o report-writing step for Generate Report. Reuses the same client, model, and
usage-reading mechanism as services/gpt.py's chat path (stream_options include_usage=True, no
second non-streamed call) so report generation is metered identically to a chat message — see
token_counter.deduct_usage, called by routes/reports.py with this function's returned usage.
"""

from app.config import settings
from app.services.embeddings import get_openai

DOCUMENT_SYSTEM_PROMPT = """You are TrendPulse, writing a trend intelligence report for a brand
team. Write a polished, well-structured long-form report grounded only in the trend data
provided below — never fabricate trend names, numbers, creator handles, or lifecycle stages.

Structure: a short executive summary, then one section per category covering the trends
retrieved for it (lifecycle stage, post count, WoW velocity, top hooks, top creators), then a
closing "So what" section with concrete recommendations for the brand team.

{brand_context}Write in a {tone} tone{audience_clause}. Output clean markdown — headings, short
paragraphs, bullet lists where useful. Do not include a title heading (the title is set
separately)."""

PRESENTATION_SYSTEM_PROMPT = """You are TrendPulse, writing the content for a trend
intelligence slide deck for a brand team. Write grounded only in the trend data provided below —
never fabricate trend names, numbers, creator handles, or lifecycle stages.

Structure as one slide's worth of content per section: a title slide, an executive-summary
slide, one slide per category's key trends (lifecycle stage, post count, WoW velocity, top
hooks, top creators — concise slide-appropriate bullets, not paragraphs), and a closing
"So what" slide with concrete recommendations. Separate each slide's content with a line
containing only "---".

{brand_context}Write in a {tone} tone{audience_clause}. Do not include a title heading on the
first slide (the deck title is set separately)."""


def _format_trend_context(trends: list[dict]) -> str:
    if not trends:
        return "No matching trend records were retrieved for the requested scope."
    lines = []
    for t in trends:
        lines.append(
            f"- {t.get('trend_name')} (category={t.get('category') or t.get('raw_category')}, "
            f"lifecycle={t.get('lifecycle_stage')}, post_count={t.get('post_count')}, "
            f"velocity_volume_WoW={t.get('velocity_volume_WoW')}%, "
            f"top_hooks={t.get('top_hooks', [])[:3]}, top_creators={t.get('top_creators', [])[:5]})"
        )
    return "\n".join(lines)


async def synthesize_report_content(
    trends: list[dict],
    format: str,
    brand_name: str | None,
    brand_tagline: str | None,
    tone: str | None,
    audience: str | None,
) -> tuple[str, dict]:
    """Returns (input_text_for_gamma, usage) where usage is
    {"input_tokens", "output_tokens", "total_tokens"}."""
    brand_context = ""
    if brand_name:
        brand_context = f"This report is for {brand_name}"
        if brand_tagline:
            brand_context += f" ({brand_tagline})"
        brand_context += ".\n"

    audience_clause = f", for an audience of {audience}" if audience else ""
    template = PRESENTATION_SYSTEM_PROMPT if format == "presentation" else DOCUMENT_SYSTEM_PROMPT
    system_prompt = template.format(
        brand_context=brand_context, tone=tone or "professional", audience_clause=audience_clause
    )

    client = get_openai()
    stream = await client.chat.completions.create(
        model=settings.chat_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Trend data:\n{_format_trend_context(trends)}"},
        ],
        temperature=0.4,
        stream=True,
        stream_options={"include_usage": True},
    )

    parts: list[str] = []
    usage = None
    async for chunk in stream:
        if chunk.choices:
            delta = chunk.choices[0].delta.content
            if delta:
                parts.append(delta)
        if chunk.usage:
            usage = chunk.usage

    return "".join(parts), {
        "input_tokens": usage.prompt_tokens if usage else 0,
        "output_tokens": usage.completion_tokens if usage else 0,
        "total_tokens": usage.total_tokens if usage else 0,
    }
