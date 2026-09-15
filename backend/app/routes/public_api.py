"""Programmatic trend data API — the "generate an API key, query trend data without the chat
interface" feature described in the build prompt's API Key Management section. Authenticated
via `Authorization: Bearer <api_key>`, consumes from the same workspace query budget as chat
(1 query per call; token budget is untouched since no GPT-4o call happens on this path — no LLM
usage occurs here to bill against).

Response shape follows the build prompt's sample API response exactly, with one substitution:
the source CSV has no per-trend `last_updated_at` (see tech.md schema deviations), so
`last_updated` here is the global `last_upload_at` from the `meta` table — the most accurate
answer available without fabricating a per-record timestamp.
"""

import hashlib
from datetime import datetime, timezone

from fastapi import APIRouter, Header, HTTPException

from app.models.taxonomy import CATEGORY_NAMES, LIFECYCLE_COLORS
from app.services.db import get_pool
from app.services.hybrid_search import get_trends_metric_sorted, get_trend_by_name

LIFECYCLE_STAGES = list(LIFECYCLE_COLORS.keys())

router = APIRouter(prefix="/api/v1", tags=["public-api"])


async def _authenticate(authorization: str | None) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing or malformed Authorization header")
    raw_key = authorization.removeprefix("Bearer ").strip()
    hashed = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

    pool = await get_pool()
    async with pool.acquire() as conn:
        key_row = await conn.fetchrow(
            "SELECT key_id, workspace_id, revoked, is_mcp_key FROM api_keys WHERE hashed_key = $1", hashed
        )
        if key_row is None or key_row["revoked"]:
            raise HTTPException(401, "Invalid or revoked API key")

        workspace = await conn.fetchrow(
            "SELECT tier, unlocked_categories, extra_categories, queries_used_this_month "
            "FROM workspaces WHERE workspace_id = $1",
            key_row["workspace_id"],
        )
        # The plain REST API is a Professional/Enterprise feature; MCP is available on every
        # plan. Checked here (not just at key-creation time) so a workspace that downgrades
        # after generating a key loses access immediately, rather than the old key silently
        # continuing to work.
        if not key_row["is_mcp_key"] and workspace["tier"] == "starter":
            raise HTTPException(403, "API access requires the Professional or Enterprise plan")
        from app.models.workspace import TIER_LIMITS
        limit = TIER_LIMITS[workspace["tier"]]["query_limit"]
        if limit is not None and workspace["queries_used_this_month"] >= limit:
            raise HTTPException(429, "Workspace has used all queries for this billing cycle")

        await conn.execute("UPDATE api_keys SET last_used_at = now() WHERE key_id = $1", key_row["key_id"])
        await conn.execute(
            "UPDATE workspaces SET queries_used_this_month = queries_used_this_month + 1 WHERE workspace_id = $1",
            key_row["workspace_id"],
        )
        await conn.execute(
            "INSERT INTO usage_logs (log_id, workspace_id, user_id, query_text, source, api_key_id) "
            "VALUES ($1, $2, $3, $4, $5, $6)",
            hashlib.sha256(f"{key_row['key_id']}-{datetime.now(timezone.utc).isoformat()}".encode()).hexdigest(),
            key_row["workspace_id"], f"api_key:{key_row['key_id']}", "programmatic API call",
            "mcp" if key_row["is_mcp_key"] else "api_key", key_row["key_id"],
        )

    allowed = (
        CATEGORY_NAMES if workspace["tier"] == "enterprise"
        else list(set((workspace["unlocked_categories"] or []) + (workspace["extra_categories"] or [])))
    )
    return {"workspace_id": key_row["workspace_id"], "allowed_categories": allowed}


async def _last_upload_at() -> str | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT value FROM meta WHERE key = 'last_upload_at'")
    if row is None:
        return None
    return row["value"].get("timestamp")


def _format_trend(t: dict, last_updated: str | None) -> dict:
    return {
        "trend_id": t["trend_id"],
        "trend_name": t["trend_name"],
        "lifecycle_stage": t["lifecycle_stage"],
        "category": t["category"] or t["raw_category"],
        "post_count": t["post_count"],
        "velocity_volume_WoW": t["velocity_volume_WoW"],
        "top_hooks": t["top_hooks"],
        "top_creators": t["top_creators"],
        "last_updated": last_updated,
    }


@router.get("/meta")
async def get_meta(authorization: str | None = Header(None)):
    """Dataset-level metadata — lets an API consumer discover the categories and lifecycle
    stages actually valid to filter on for this workspace, plus how fresh the data is, without
    hardcoding those values or paging through /trends to infer them."""
    auth = await _authenticate(authorization)

    pool = await get_pool()
    async with pool.acquire() as conn:
        total = await conn.fetchval(
            "SELECT count(*) FROM trends WHERE category = ANY($1::text[])", auth["allowed_categories"]
        )
        stage_rows = await conn.fetch(
            "SELECT lifecycle_stage, count(*) AS n FROM trends WHERE category = ANY($1::text[]) "
            "GROUP BY lifecycle_stage",
            auth["allowed_categories"],
        )

    return {
        "categories": auth["allowed_categories"],
        "lifecycle_stages": LIFECYCLE_STAGES,
        "last_updated": await _last_upload_at(),
        "total_trends": total,
        "trends_by_lifecycle_stage": {r["lifecycle_stage"]: r["n"] for r in stage_rows},
    }


@router.get("/trends")
async def list_trends(
    category: str | None = None,
    lifecycle_stage: str | None = None,
    limit: int = 20,
    authorization: str | None = Header(None),
):
    auth = await _authenticate(authorization)
    if category and category not in auth["allowed_categories"]:
        raise HTTPException(403, f"Category '{category}' isn't included in this workspace's plan")

    results = await get_trends_metric_sorted("post_count", auth["allowed_categories"], category, top_k=min(limit, 100))
    if lifecycle_stage:
        results = [t for t in results if t["lifecycle_stage"].lower() == lifecycle_stage.lower()]

    last_updated = await _last_upload_at()
    return {"trends": [_format_trend(t, last_updated) for t in results]}


@router.get("/trends/{trend_name}")
async def get_trend(trend_name: str, authorization: str | None = Header(None)):
    auth = await _authenticate(authorization)
    trend = await get_trend_by_name(trend_name, auth["allowed_categories"])
    if trend is None:
        raise HTTPException(404, "Trend not found (or not included in this workspace's plan)")
    last_updated = await _last_upload_at()
    return _format_trend(trend, last_updated)
