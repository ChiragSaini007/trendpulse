"""Supabase Storage — first real use of the `supabase_url`/`supabase_secret_key` settings
(previously unused, reserved in config.py for exactly this). Holds generated trend imagery in a
public bucket; asyncpg/Postgres access elsewhere in the app is untouched — this only talks to
Supabase's Storage API, not its Postgres connection.
"""

from supabase import acreate_client, AsyncClient
from storage3.types import CreateOrUpdateBucketOptions

from app.config import settings

BUCKET = "trend-images"

_client: AsyncClient | None = None
_bucket_ready = False


async def _get_client() -> AsyncClient:
    global _client
    if _client is None:
        _client = await acreate_client(settings.supabase_url, settings.supabase_secret_key)
    return _client


async def _ensure_bucket(client: AsyncClient) -> None:
    global _bucket_ready
    if _bucket_ready:
        return
    try:
        await client.storage.get_bucket(BUCKET)
    except Exception:
        await client.storage.create_bucket(
            BUCKET,
            options=CreateOrUpdateBucketOptions(public=True, allowed_mime_types=["image/png"]),
        )
    _bucket_ready = True


async def upload_trend_image(trend_id: str, image_bytes: bytes) -> str:
    client = await _get_client()
    await _ensure_bucket(client)
    path = f"{trend_id}.png"
    await client.storage.from_(BUCKET).upload(
        path, image_bytes, file_options={"content-type": "image/png", "upsert": "true"},
    )
    return await client.storage.from_(BUCKET).get_public_url(path)
