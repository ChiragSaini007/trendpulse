"""Per-trend illustrative imagery — one gpt-image-2.5-flare call per trend, cached forever in
Supabase Storage (see storage.py) and never regenerated. Called lazily from
routes/trend_images.py on first view of a trend, not from CSV ingest (see that route for why).
"""

import base64

from app.config import settings
from app.services.embeddings import get_openai

STYLE_SUFFIX = (
    "Vibrant editorial illustration, warm saturated colors, modern flat digital art style, "
    "no text or logos, clean composition suitable for a small card thumbnail."
)


def build_image_prompt(trend_name: str, category: str | None, top_hooks: list[str]) -> str:
    hook_hint = f" featuring the hook \"{top_hooks[0]}\"" if top_hooks else ""
    category_hint = f" in the {category} category" if category else ""
    return (
        f"An illustration representing the Instagram trend \"{trend_name}\"{category_hint}"
        f"{hook_hint}. {STYLE_SUFFIX}"
    )


async def generate_trend_image(trend_name: str, category: str | None, top_hooks: list[str]) -> bytes:
    client = get_openai()
    prompt = build_image_prompt(trend_name, category, top_hooks)
    result = await client.images.generate(
        model=settings.image_model,
        prompt=prompt,
        size="1536x1024",
        quality="low",
    )
    return base64.b64decode(result.data[0].b64_json)
