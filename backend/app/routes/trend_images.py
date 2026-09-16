"""Per-trend illustrative image, generated lazily on first view and cached forever.

Deliberately unauthenticated (unlike every other /api/trends-adjacent read in this app):
- The image itself reveals no trend name, numbers, or creator handles — just a generic
  illustration, so it isn't the kind of workspace-scoped data the rest of the app gates.
- `trend_id` values aren't guessable in a way that matters, and a guess that doesn't match a
  real row 404s before any OpenAI call is made — cost exposure is bounded to "one generation
  per real trend in the database," not per request.
This lets the frontend point a plain <img src> at this endpoint with no token plumbing.
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse

from app.services.db import get_pool
from app.services.trend_images import generate_trend_image
from app.services.storage import upload_trend_image

router = APIRouter(prefix="/api/trends", tags=["trend-images"])


@router.get("/{trend_id}/image")
async def get_trend_image(trend_id: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        trend = await conn.fetchrow(
            "SELECT trend_name, category, raw_category, top_hooks, image_url "
            "FROM trends WHERE trend_id = $1",
            trend_id,
        )
    if trend is None:
        raise HTTPException(404, "Trend not found")

    if trend["image_url"]:
        return RedirectResponse(trend["image_url"], status_code=307)

    category = trend["category"] or trend["raw_category"]
    image_bytes = await generate_trend_image(trend["trend_name"], category, trend["top_hooks"] or [])
    image_url = await upload_trend_image(trend_id, image_bytes)

    async with pool.acquire() as conn:
        await conn.execute("UPDATE trends SET image_url = $2 WHERE trend_id = $1", trend_id, image_url)

    return RedirectResponse(image_url, status_code=307)
