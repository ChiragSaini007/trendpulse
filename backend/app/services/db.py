"""Postgres (Supabase) access layer — replaces the original MongoDB design.

Connects via asyncpg directly to the Supabase project's Postgres connection string, not the
supabase-py / PostgREST client — hybrid retrieval needs native full-text search (tsvector) and
JSONB queries that are far more natural in raw SQL than PostgREST's REST-style query builder.
Supabase still owns hosting, backups, and dashboard visibility into these same tables; nothing
about using asyncpg opts out of that. See tech.md for the full rationale.
"""

import json
from pathlib import Path

import asyncpg
from app.config import settings

_pool: asyncpg.Pool | None = None

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema.sql"


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            settings.supabase_db_url,
            min_size=1,
            max_size=10,
            init=_register_codecs,
            # Supabase's connection poolers (Session/Transaction mode PgBouncer) don't support
            # asyncpg's default server-side prepared-statement caching across pooled
            # connections — a very common failure mode when pointing asyncpg at a pooled
            # Supabase connection string. Disabling the cache costs a little performance at our
            # scale and makes the pool work correctly regardless of which connection string
            # variant (direct vs. Session pooler vs. Transaction pooler) is configured.
            statement_cache_size=0,
        )
    return _pool


async def _register_codecs(conn: asyncpg.Connection) -> None:
    # asyncpg has no native Python dict <-> jsonb mapping out of the box.
    await conn.set_type_codec(
        "jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog", format="text"
    )


async def ensure_schema() -> None:
    pool = await get_pool()
    ddl = SCHEMA_PATH.read_text()
    async with pool.acquire() as conn:
        await conn.execute(ddl)


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
