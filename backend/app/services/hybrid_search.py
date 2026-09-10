"""Hybrid retrieval — keyword (Postgres full-text search) + semantic (Pinecone), merged and
deduped. Implementation follows the hybrid_search() pseudocode in TrendPulse_Build_Prompt_v2.md;
the keyword leg uses Postgres `tsvector`/`websearch_to_tsquery` against `trends.search_vector`
(trend_name/description/top_concepts/top_hooks — see schema.sql) instead of Mongo's `$text`.

Every retrieval function accepts `allowed_categories`: the workspace's tier-unlocked category
list. Results outside it are never returned to the chat/API layer — this is where category
tier-gating is enforced, not just in the UI.
"""

from app.services.db import get_pool
from app.services.pinecone_client import get_index
from app.services.embeddings import embed_query

DEFAULT_TOP_K = 10

TREND_COLUMNS = """
  trend_id, trend_name, type, lifecycle_stage, business_group, category, raw_category,
  subcategory, description, post_count, unique_creators, total_engagement, avg_engagement,
  velocity_volume_wow AS "velocity_volume_WoW", velocity_engagement_wow AS "velocity_engagement_WoW",
  weekly_posts, weekly_avg_engagement, gender_split, region_split, languages, organic_vs_paid,
  top_formats, top_concepts, top_hooks, top_audio, top_creators, creator_post_map, top_brands,
  hul_brands_mapping, non_hul_competitor_mapping, sample_posts, first_detected_at,
  last_updated_at, is_scoped
"""


def _category_clause(allowed_categories: list[str] | None, category: str | None, start_idx: int):
    """Returns (sql_clause, params) for filtering on category/allowed_categories."""
    if category:
        return f"AND category = ${start_idx}", [category]
    if allowed_categories is not None:
        return f"AND category = ANY(${start_idx}::text[])", [allowed_categories]
    return "", []


async def mongo_keyword_search(query: str, allowed_categories: list[str] | None,
                                category: str | None, top_k: int) -> list[dict]:
    """Keyword leg of hybrid search — named to match the spec's pseudocode function name,
    now backed by Postgres full-text search rather than MongoDB."""
    pool = await get_pool()
    category_clause, category_params = _category_clause(allowed_categories, category, 3)
    sql = f"""
        SELECT {TREND_COLUMNS}
        FROM trends
        WHERE search_vector @@ websearch_to_tsquery('english', $1)
        {category_clause}
        ORDER BY ts_rank(search_vector, websearch_to_tsquery('english', $1)) DESC
        LIMIT $2
    """
    async with pool.acquire() as conn:
        rows = await conn.fetch(sql, query, top_k, *category_params)
    return [dict(r) for r in rows]


async def pinecone_semantic_search(query: str, allowed_categories: list[str] | None,
                                    category: str | None, top_k: int) -> list[str]:
    index = get_index()
    query_embedding = await embed_query(query)

    pinecone_filter: dict = {}
    if category:
        pinecone_filter["category"] = category
    elif allowed_categories is not None:
        pinecone_filter["category"] = {"$in": allowed_categories}

    results = index.query(vector=query_embedding, top_k=top_k, filter=pinecone_filter or None,
                           include_metadata=True)
    return [match.id for match in results.matches]


def _deduplicate_and_rank(keyword_results: list[dict], pinecone_full: list[dict],
                           pinecone_ids_order: list[str]) -> list[dict]:
    """Pinecone results ranked higher, per spec."""
    by_id: dict[str, dict] = {}
    ordered_ids: list[str] = []

    for trend_id in pinecone_ids_order:
        match = next((d for d in pinecone_full if d["trend_id"] == trend_id), None)
        if match and trend_id not in by_id:
            by_id[trend_id] = match
            ordered_ids.append(trend_id)

    for doc in keyword_results:
        if doc["trend_id"] not in by_id:
            by_id[doc["trend_id"]] = doc
            ordered_ids.append(doc["trend_id"])

    return [by_id[i] for i in ordered_ids]


async def _fetch_by_ids(trend_ids: list[str]) -> list[dict]:
    if not trend_ids:
        return []
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            f"SELECT {TREND_COLUMNS} FROM trends WHERE trend_id = ANY($1::text[])", trend_ids
        )
    return [dict(r) for r in rows]


async def hybrid_search(query: str, allowed_categories: list[str] | None = None,
                         category: str | None = None, top_k: int = DEFAULT_TOP_K) -> list[dict]:
    keyword_results = await mongo_keyword_search(query, allowed_categories, category, top_k)
    pinecone_ids = await pinecone_semantic_search(query, allowed_categories, category, top_k)
    pinecone_full = await _fetch_by_ids(pinecone_ids)

    merged = _deduplicate_and_rank(keyword_results, pinecone_full, pinecone_ids)
    return merged[:top_k]


async def get_trend_by_name(name: str, allowed_categories: list[str] | None = None) -> dict | None:
    pool = await get_pool()
    category_clause, category_params = _category_clause(allowed_categories, None, 2)
    sql = f"SELECT {TREND_COLUMNS} FROM trends WHERE trend_name ILIKE $1 {category_clause} LIMIT 1"
    async with pool.acquire() as conn:
        row = await conn.fetchrow(sql, name, *category_params)
    return dict(row) if row else None


async def get_trends_metric_sorted(sort_field: str, allowed_categories: list[str] | None,
                                    category: str | None, descending: bool = True,
                                    top_k: int = DEFAULT_TOP_K) -> list[dict]:
    pool = await get_pool()
    # sort_field comes from a fixed allowlist in routes/chat.py (METRIC_SORT_FIELD_MAP), never
    # user input directly, so interpolating the column name here is safe from injection.
    column = {"velocity_volume_WoW": "velocity_volume_wow", "velocity_engagement_WoW": "velocity_engagement_wow",
              "post_count": "post_count", "unique_creators": "unique_creators"}.get(sort_field, "velocity_volume_wow")
    direction = "DESC" if descending else "ASC"
    category_clause, category_params = _category_clause(allowed_categories, category, 2)
    sql = f"""
        SELECT {TREND_COLUMNS} FROM trends
        WHERE true {category_clause}
        ORDER BY {column} {direction} NULLS LAST
        LIMIT $1
    """
    async with pool.acquire() as conn:
        rows = await conn.fetch(sql, top_k, *category_params)
    return [dict(r) for r in rows]
