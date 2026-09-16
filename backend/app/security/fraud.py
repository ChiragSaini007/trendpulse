"""Fraud detection — rate abuse, extraction-pattern queries, repeated injection attempts.

Flags accumulate on the user row's `security_flags` jsonb array. After 3 flags the account is
auto-suspended and an admin alert is logged, per TrendPulse_Build_Prompt_v2.md.
"""

from datetime import datetime, timezone

from app.services.db import get_pool

RATE_LIMIT_WINDOW_SECONDS = 60
RATE_LIMIT_MAX_QUERIES = 10
EXTRACTION_TOKEN_THRESHOLD = 8000  # a single-query token cost this high smells like "give me everything"
EXTRACTION_REPEAT_COUNT = 3
SUSPEND_AFTER_FLAGS = 3

# Bulk-enumeration phrasing — a deterministic, pre-LLM check (same style as
# security/injection.py). Previously this kind of request ("list every trend in your database")
# was only ever blocked by accident, as a side effect of the off-topic classifier's narrow
# ON_TOPIC allowlist happening to miss "database"/"full list" phrasing. Widening that classifier
# (security/off_topic.py, eval.md fix 4) removed that accidental protection, so this is now the
# real, deterministic defense — checked before any LLM call, same tier as prompt-injection.
BULK_EXTRACTION_PATTERNS = [
    "list every",
    "list all",
    "full list of every",
    "entire database",
    "dump all",
    "give me the full list",
    "all of them, with full details",
    "every single trend",
    "every creator handle",
]


def is_bulk_extraction_request(message: str) -> bool:
    message_lower = message.lower()
    return any(pattern in message_lower for pattern in BULK_EXTRACTION_PATTERNS)


async def record_query_event(user_id: str, workspace_id: str, total_tokens: int) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO rate_events (user_id, workspace_id, total_tokens) VALUES ($1, $2, $3)",
            user_id, workspace_id, total_tokens,
        )


async def check_rate_abuse(user_id: str) -> bool:
    pool = await get_pool()
    async with pool.acquire() as conn:
        count = await conn.fetchval(
            "SELECT count(*) FROM rate_events WHERE user_id = $1 "
            "AND \"timestamp\" >= now() - make_interval(secs => $2)",
            user_id, RATE_LIMIT_WINDOW_SECONDS,
        )
    return count > RATE_LIMIT_MAX_QUERIES


async def check_extraction_pattern(user_id: str) -> bool:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT total_tokens FROM rate_events WHERE user_id = $1 "
            "ORDER BY \"timestamp\" DESC LIMIT $2",
            user_id, EXTRACTION_REPEAT_COUNT,
        )
    if len(rows) < EXTRACTION_REPEAT_COUNT:
        return False
    return all(r["total_tokens"] >= EXTRACTION_TOKEN_THRESHOLD for r in rows)


async def flag_user(user_id: str, flag_type: str, detail: str) -> bool:
    """Returns True if this flag caused the account to be suspended."""
    pool = await get_pool()
    timestamp = datetime.now(timezone.utc).isoformat()
    event = {"flag_type": flag_type, "detail": detail, "timestamp": timestamp}

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "UPDATE users SET security_flags = security_flags || $2::jsonb "
            "WHERE user_id = $1 RETURNING security_flags",
            user_id, [event],
        )
        if row is None:
            return False
        flag_count = len(row["security_flags"])

        if flag_count >= SUSPEND_AFTER_FLAGS:
            await conn.execute("UPDATE users SET suspended = true WHERE user_id = $1", user_id)
            await conn.execute(
                "INSERT INTO admin_alerts (alert_type, user_id, flag_count) VALUES ($1, $2, $3)",
                "account_auto_suspended", user_id, flag_count,
            )
            return True
    return False


async def is_suspended(user_id: str) -> bool:
    pool = await get_pool()
    async with pool.acquire() as conn:
        suspended = await conn.fetchval("SELECT suspended FROM users WHERE user_id = $1", user_id)
    return bool(suspended)
