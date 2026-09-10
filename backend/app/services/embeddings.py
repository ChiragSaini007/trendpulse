from openai import AsyncOpenAI
from app.config import settings
from app.models.trend import Trend

_client: AsyncOpenAI | None = None


def get_openai() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(api_key=settings.openai_api_key)
    return _client


def build_embedding_document(trend: Trend) -> str:
    """Per TrendPulse_Build_Prompt_v2.md: metric fields are never embedded, only semantic
    fields. `subcategory` and `top_audio` are empty in the source data, so those clauses are
    omitted rather than embedding "None" or an empty label.
    """
    parts = [f"{trend.trend_name}.", f"{trend.description}", f"Category: {trend.category or trend.raw_category}."]
    if trend.subcategory:
        parts.append(f"Subcategory: {trend.subcategory}.")
    parts.append(f"Business group: {trend.business_group}.")
    parts.append(f"Type: {trend.type}.")
    if trend.top_concepts:
        parts.append(f"Top concepts: {', '.join(trend.top_concepts)}.")
    if trend.top_hooks:
        parts.append(f"Top hooks: {', '.join(trend.top_hooks)}.")
    if trend.top_formats:
        parts.append(f"Top formats: {', '.join(trend.top_formats.keys())}.")
    if trend.top_audio:
        parts.append(f"Top audio: {', '.join(trend.top_audio)}.")
    return " ".join(parts)


async def embed_texts(texts: list[str]) -> list[list[float]]:
    client = get_openai()
    response = await client.embeddings.create(input=texts, model=settings.embedding_model)
    return [d.embedding for d in response.data]


async def embed_query(query: str) -> list[float]:
    result = await embed_texts([query])
    return result[0]
