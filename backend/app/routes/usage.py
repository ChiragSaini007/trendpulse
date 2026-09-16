"""Usage dashboard — build order step 10 (`/usage`)."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.models.workspace import TIER_LIMITS
from app.security.clerk_auth import require_workspace_member, require_same_workspace
from app.services.db import get_pool

router = APIRouter(prefix="/api/usage", tags=["usage"])


def _zero_filled_daily(rows: list, window_start: datetime) -> list[dict]:
    """The query only returns rows for days with activity — a sparse/new workspace would
    otherwise send the frontend a 1-2 point series, which its bar chart (each bar sized
    `flex-1`, one hue) renders as a single giant block rather than a real 30-day chart. Fill
    every day in the window so the chart always shows a full, evenly-spaced series."""
    by_date = {r["day"].date(): r for r in rows}
    start_date = window_start.date()
    today = datetime.now(timezone.utc).date()
    days = (today - start_date).days + 1
    out = []
    for i in range(days):
        d = start_date + timedelta(days=i)
        r = by_date.get(d)
        out.append({"date": d.isoformat(), "queries": r["queries"] if r else 0, "tokens": r["tokens"] if r else 0})
    return out


@router.get("/{workspace_id}")
async def get_usage(workspace_id: str, current_user: dict = Depends(require_workspace_member)):
    require_same_workspace(current_user, workspace_id)
    is_owner = current_user["role"] == "owner"

    pool = await get_pool()
    async with pool.acquire() as conn:
        workspace = await conn.fetchrow(
            "SELECT tier, queries_used_this_month, tokens_used_this_month, token_top_up_balance, "
            "billing_cycle_reset_day, created_at FROM workspaces WHERE workspace_id = $1",
            workspace_id,
        )
        if workspace is None:
            raise HTTPException(404, "Workspace not found")

        window_start = datetime.now(timezone.utc) - timedelta(days=30)
        # "ambiguous" rows are logged for QA (per spec) but never consume budget (they return a
        # clarifying question before reaching deduct_usage in routes/chat.py) — excluded here so
        # the chart's query count matches workspaces.queries_used_this_month, not usage_logs'
        # raw row count, which also includes those unbudgeted clarifying-question turns.
        daily_rows = await conn.fetch(
            "SELECT date_trunc('day', \"timestamp\") AS day, "
            "count(*) FILTER (WHERE blocked_reason IS NULL AND intent_type != 'ambiguous') AS queries, "
            "coalesce(sum(total_tokens), 0) AS tokens "
            "FROM usage_logs WHERE workspace_id = $1 AND \"timestamp\" >= $2 "
            "GROUP BY day ORDER BY day",
            workspace_id, window_start,
        )

        top_queries = await conn.fetch(
            "SELECT query_text, total_tokens, \"timestamp\" FROM usage_logs "
            "WHERE workspace_id = $1 AND total_tokens > 0 "
            "ORDER BY total_tokens DESC LIMIT 10",
            workspace_id,
        )

        per_member = None
        if is_owner:
            member_rows = await conn.fetch(
                "SELECT user_id, email, role, queries_used_this_month, tokens_used_this_month "
                "FROM users WHERE workspace_id = $1 ORDER BY queries_used_this_month DESC",
                workspace_id,
            )
            per_member = [dict(r) for r in member_rows]

    limits = TIER_LIMITS[workspace["tier"]]
    tokens_available = limits["token_budget"] + workspace["token_top_up_balance"]

    reset_day = workspace["billing_cycle_reset_day"] or 1
    now = datetime.now(timezone.utc)
    next_reset = now.replace(day=min(reset_day, 28), hour=0, minute=0, second=0, microsecond=0)
    if next_reset <= now:
        month = next_reset.month % 12 + 1
        year = next_reset.year + (1 if next_reset.month == 12 else 0)
        next_reset = next_reset.replace(year=year, month=month)

    return {
        "tier": workspace["tier"],
        "queries_used": workspace["queries_used_this_month"],
        "query_limit": limits["query_limit"],
        "tokens_used": workspace["tokens_used_this_month"],
        "token_budget": tokens_available,
        "token_top_up_balance": workspace["token_top_up_balance"],
        "billing_cycle_reset_date": next_reset.date().isoformat(),
        "daily": _zero_filled_daily(daily_rows, window_start),
        "top_queries": [
            {"query_text": r["query_text"], "total_tokens": r["total_tokens"], "timestamp": r["timestamp"].isoformat()}
            for r in top_queries
        ],
        "per_member": per_member,
    }
