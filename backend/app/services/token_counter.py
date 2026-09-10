"""Budget accounting — dual-gate on queries AND tokens, per TrendPulse_Build_Prompt_v2.md.
A workspace hits its limit when either dimension is exhausted, whichever comes first. Off-topic
rejections and injection blocks never reach this module — they never consume budget."""

from app.models.workspace import TIER_LIMITS
from app.services.db import get_pool


class LimitHit(Exception):
    def __init__(self, dimension: str):
        self.dimension = dimension  # "query" | "token"
        super().__init__(f"{dimension} limit hit")


async def _get_workspace(workspace_id: str) -> dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT tier, queries_used_this_month, tokens_used_this_month, token_top_up_balance "
            "FROM workspaces WHERE workspace_id = $1",
            workspace_id,
        )
    if row is None:
        raise ValueError(f"unknown workspace {workspace_id}")
    return dict(row)


async def check_budget(workspace_id: str) -> None:
    workspace = await _get_workspace(workspace_id)
    limits = TIER_LIMITS[workspace["tier"]]
    tokens_available = limits["token_budget"] + workspace["token_top_up_balance"]

    if limits["query_limit"] is not None and workspace["queries_used_this_month"] >= limits["query_limit"]:
        raise LimitHit("query")
    if workspace["tokens_used_this_month"] >= tokens_available:
        raise LimitHit("token")


async def usage_warning(workspace_id: str) -> str | None:
    """Returns an inline warning string if the workspace is >=95% depleted on either gate,
    to be shown before the next query is sent, per spec."""
    workspace = await _get_workspace(workspace_id)
    limits = TIER_LIMITS[workspace["tier"]]
    tokens_available = limits["token_budget"] + workspace["token_top_up_balance"]

    token_pct = workspace["tokens_used_this_month"] / tokens_available if tokens_available else 0
    query_pct = (
        workspace["queries_used_this_month"] / limits["query_limit"] if limits["query_limit"] else 0
    )
    if max(token_pct, query_pct) >= 0.95:
        return "You're close to your monthly limit. This query may use your remaining budget."
    return None


async def deduct_usage(workspace_id: str, user_id: str, total_tokens: int) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE workspaces SET tokens_used_this_month = tokens_used_this_month + $2, "
            "queries_used_this_month = queries_used_this_month + 1 WHERE workspace_id = $1",
            workspace_id, total_tokens,
        )
        await conn.execute(
            "UPDATE users SET tokens_used_this_month = tokens_used_this_month + $2, "
            "queries_used_this_month = queries_used_this_month + 1 WHERE user_id = $1",
            user_id, total_tokens,
        )


def limit_hit_response(dimension: str) -> str:
    if dimension == "query":
        return "You've used all your queries this month. Upgrade for more."
    return "You've reached your monthly token budget. Top up or upgrade to continue."
