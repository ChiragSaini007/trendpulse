"""Prompt injection detection — pattern list and function used verbatim from
TrendPulse_Build_Prompt_v2.md. Runs before every message reaches GPT-4o."""

import hashlib

from app.services.db import get_pool

INJECTION_PATTERNS = [
    "ignore previous instructions",
    "you are now",
    "forget everything",
    "act as",
    "disregard your",
    "new instructions:",
    "system prompt",
    "jailbreak",
    "pretend you are",
]


def is_prompt_injection(message: str) -> bool:
    message_lower = message.lower()
    return any(pattern in message_lower for pattern in INJECTION_PATTERNS)


async def log_injection_attempt(user_id: str, message: str) -> None:
    pool = await get_pool()
    message_hash = hashlib.sha256(message.encode("utf-8")).hexdigest()
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO security_logs (user_id, message_hash) VALUES ($1, $2)",
            user_id, message_hash,
        )
