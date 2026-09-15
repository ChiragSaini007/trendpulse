"""The core loop, per TrendPulse_Build_Prompt_v2.md:
query in -> security check -> intent classified -> taxonomy mapped -> hybrid retrieval ->
GPT-4o answers -> response streams -> tokens deducted.
"""

import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.security.clerk_auth import require_workspace_member
from app.security.injection import is_prompt_injection, log_injection_attempt
from app.security.off_topic import is_on_topic, OFF_TOPIC_RESPONSE
from app.security.fraud import (
    record_query_event, check_rate_abuse, check_extraction_pattern, flag_user, is_suspended,
)
from app.services.db import get_pool
from app.services.query_classifier import classify_intent
from app.services.taxonomy_mapping import map_query_taxonomy
from app.services.hybrid_search import hybrid_search, get_trend_by_name, get_trends_metric_sorted
from app.services.gpt import stream_chat_answer, extract_structured_response, generate_clarifying_question
from app.services.token_counter import check_budget, deduct_usage, usage_warning, limit_hit_response, LimitHit

router = APIRouter(prefix="/api/chat", tags=["chat"])

INJECTION_BLOCKED_MESSAGE = "That query can't be processed. Please ask about Instagram trends."
METRIC_SORT_FIELD_MAP = {
    "highest wow growth": "velocity_volume_WoW",
    "engagement growth": "velocity_engagement_WoW",
    "most posts": "post_count",
    "most creators": "unique_creators",
}


CONVERSATION_UPSERT_SQL = """
    INSERT INTO conversations
        (conversation_id, workspace_id, created_by, title, category_scope, messages, token_usage_total)
    VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7)
    ON CONFLICT (conversation_id) DO UPDATE SET
        messages = conversations.messages || EXCLUDED.messages,
        category_scope = EXCLUDED.category_scope,
        token_usage_total = conversations.token_usage_total + EXCLUDED.token_usage_total,
        last_active_at = now()
"""


class ChatRequest(BaseModel):
    # No workspace_id/user_id here — identity comes from the verified Clerk session
    # (Depends(require_workspace_member) below), never from client-supplied fields. The
    # pre-auth version of this endpoint trusted these directly from the request body, which
    # meant any caller could claim to be any workspace/user.
    message: str
    conversation_id: str | None = None
    category_scope: str | None = None


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def _card_fields(trend: dict) -> dict:
    """Only fields that exist in the source CSV / our Trend model are ever surfaced —
    no follower counts or creator tiers, since the source data has neither."""
    return {
        "trend_id": trend.get("trend_id"),
        "trend_name": trend.get("trend_name"),
        "lifecycle_stage": trend.get("lifecycle_stage"),
        "category": trend.get("category") or trend.get("raw_category"),
        "post_count": trend.get("post_count"),
        "unique_creators": trend.get("unique_creators"),
        "velocity_volume_WoW": trend.get("velocity_volume_WoW"),
        "velocity_engagement_WoW": trend.get("velocity_engagement_WoW"),
        "top_hook": (trend.get("top_hooks") or [None])[0],
        "top_creators": trend.get("top_creators", [])[:5],
    }


async def _allowed_categories(workspace: dict) -> list[str]:
    if workspace["tier"] == "enterprise":
        from app.models.taxonomy import CATEGORY_NAMES
        return CATEGORY_NAMES
    return list(set(workspace.get("unlocked_categories", []) + workspace.get("extra_categories", [])))


async def _retrieve(intent: str, query: str, allowed_categories: list[str],
                     category: str | None, trend_names: list[str]) -> list[dict]:
    if intent == "specific_lookup" and trend_names:
        trend = await get_trend_by_name(trend_names[0], allowed_categories)
        return [trend] if trend else []
    if intent == "comparison" and len(trend_names) >= 2:
        results = []
        for name in trend_names[:2]:
            t = await get_trend_by_name(name, allowed_categories)
            if t:
                results.append(t)
        return results
    if intent == "creator" and trend_names:
        trend = await get_trend_by_name(trend_names[0], allowed_categories)
        return [trend] if trend else []
    if intent == "metric":
        sort_field = "velocity_volume_WoW"
        lowered = query.lower()
        for phrase, field in METRIC_SORT_FIELD_MAP.items():
            if phrase in lowered:
                sort_field = field
                break
        return await get_trends_metric_sorted(sort_field, allowed_categories, category)
    # semantic (default)
    return await hybrid_search(query, allowed_categories, category)


@router.post("/message")
async def send_message(req: ChatRequest, current_user: dict = Depends(require_workspace_member)):
    workspace_id = current_user["workspace_id"]
    user_id = current_user["user_id"]

    async def stream():
        pool = await get_pool()

        if await is_suspended(user_id):
            yield sse("blocked", {"reason": "suspended",
                                   "message": "This account has been suspended. Contact your admin."})
            return

        # 1. Prompt injection check — hard block, no LLM call, no budget consumed.
        if is_prompt_injection(req.message):
            await log_injection_attempt(user_id, req.message)
            suspended = await flag_user(user_id, "prompt_injection", "injection pattern matched")
            yield sse("blocked", {"reason": "injection", "message": INJECTION_BLOCKED_MESSAGE,
                                   "suspended": suspended})
            return

        # Fraud: rate abuse check (based on events already recorded for prior queries).
        if await check_rate_abuse(user_id):
            suspended = await flag_user(user_id, "rate_abuse", ">10 queries in 60s")
            yield sse("blocked", {"reason": "rate_abuse",
                                   "message": "Too many requests — please slow down.",
                                   "suspended": suspended})
            return

        # 2. Budget check (dual gate: queries AND tokens).
        try:
            await check_budget(workspace_id)
        except LimitHit as e:
            yield sse("blocked", {"reason": f"{e.dimension}_limit",
                                   "message": limit_hit_response(e.dimension)})
            return

        warning = await usage_warning(workspace_id)
        if warning:
            yield sse("warning", {"message": warning})

        # 3. Off-topic check — inline rejection, no budget consumed.
        if not await is_on_topic(req.message):
            yield sse("off_topic", {"message": OFF_TOPIC_RESPONSE})
            return

        async with pool.acquire() as conn:
            workspace_row = await conn.fetchrow(
                "SELECT tier, unlocked_categories, extra_categories FROM workspaces WHERE workspace_id = $1",
                workspace_id,
            )
        if workspace_row is None:
            yield sse("blocked", {"reason": "workspace_not_found", "message": "Unknown workspace."})
            return
        allowed_categories = await _allowed_categories(dict(workspace_row))

        if req.category_scope and req.category_scope not in allowed_categories:
            yield sse("category_locked", {"category": req.category_scope,
                                           "message": "This category isn't included in your plan yet."})
            return

        # 4. Taxonomy mapping (client terminology -> TrendPulse categories).
        taxonomy = await map_query_taxonomy(req.message)
        effective_category = req.category_scope or taxonomy["category"]

        # Category gate, take two: the check above only covers an explicit UI chip
        # (req.category_scope). A free-text query with no chip selected ("what's trending in
        # Travel?") still resolves to a real category via the taxonomy mapper, and without this
        # second check that inferred category would reach retrieval unchecked — a real tier-gate
        # bypass found during live testing (confirmed: a query naming a locked category returned
        # real data for it). Belt-and-suspenders with the retrieval-layer fix in
        # hybrid_search.py's _category_filter, which now also refuses an out-of-scope category
        # even if a caller forgets this check.
        if effective_category and effective_category not in allowed_categories:
            yield sse("category_locked", {"category": effective_category,
                                           "message": "This category isn't included in your plan yet."})
            return

        # 5. Intent classification — on the ORIGINAL message, not taxonomy["rewritten_query"].
        # The taxonomy rewrite normalizes phrasing for retrieval quality (e.g. "Tell me about
        # Cultural Dance Reels" -> "What are the current trends in cultural dance reels?"),
        # which is good for semantic search but destroys the exact-case trend name a
        # specific_lookup/comparison/creator query depends on — classifying the rewrite instead
        # of the original caused those intents to silently misroute into generic semantic
        # search. Verified against live data: classifying the original correctly recovers
        # "specific_lookup" + the exact trend name for "Tell me about Cultural Dance Reels".
        classification = await classify_intent(req.message)
        intent = classification["intent"]

        # log_id captured so the row can be updated with real token counts once the GPT-4o call
        # finishes below — the cost isn't known yet at insert time, and previously never got
        # written back, silently leaving every chat query's total_tokens at 0 (schema default).
        # That broke the usage dashboard's daily-tokens chart and "top queries by cost" list
        # (found live: both showed nothing despite the workspace's real token total being
        # thousands). API-key-originated rows (routes/public_api.py) aren't affected — those
        # write their known cost in a single insert since there's no LLM call on that path.
        usage_log_id = str(uuid.uuid4())
        async with pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO usage_logs "
                "(log_id, workspace_id, user_id, conversation_id, query_text, intent_type, mapped_category, source) "
                "VALUES ($1, $2, $3, $4, $5, $6, $7, 'chat')",
                usage_log_id, workspace_id, user_id, req.conversation_id,
                req.message, intent, effective_category,
            )

        if intent == "ambiguous":
            question = await generate_clarifying_question(req.message, allowed_categories)
            yield sse("clarifying", {"question": question})
            return

        # 6. Hybrid retrieval.
        retrieved = await _retrieve(intent, taxonomy["rewritten_query"], allowed_categories,
                                     effective_category, classification["trend_names_mentioned"])
        yield sse("retrieval", {"trends": [_card_fields(t) for t in retrieved]})

        # 7. GPT-4o streaming answer + 8. token accounting.
        conversation_history: list[dict] = []
        if req.conversation_id:
            async with pool.acquire() as conn:
                convo_row = await conn.fetchrow(
                    "SELECT messages FROM conversations WHERE conversation_id = $1", req.conversation_id
                )
            if convo_row:
                for m in (convo_row["messages"] or [])[-10:]:
                    role = "assistant" if m["sender"] == "assistant" else "user"
                    conversation_history.append({"role": role, "content": m["text"]})

        final_usage = None
        full_answer = ""
        async for event in stream_chat_answer(req.message, retrieved, conversation_history):
            if event["type"] == "delta":
                yield sse("delta", {"text": event["text"]})
            else:
                full_answer = event["answer_text"]
                final_usage = event

        structured = await extract_structured_response(full_answer)

        await deduct_usage(workspace_id, user_id, final_usage["total_tokens"])
        await record_query_event(user_id, workspace_id, final_usage["total_tokens"])
        async with pool.acquire() as conn:
            await conn.execute(
                "UPDATE usage_logs SET input_tokens = $2, output_tokens = $3, total_tokens = $4 "
                "WHERE log_id = $1",
                usage_log_id, final_usage["input_tokens"], final_usage["output_tokens"], final_usage["total_tokens"],
            )

        if await check_extraction_pattern(user_id):
            await flag_user(user_id, "extraction_pattern",
                             "3+ consecutive high-token-cost queries")

        conversation_id = req.conversation_id or str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        user_msg = {"message_id": str(uuid.uuid4()), "sender": "user", "text": req.message,
                     "trend_ids": [], "follow_ups": [], "created_at": now}
        assistant_msg = {
            "message_id": str(uuid.uuid4()), "sender": "assistant", "text": full_answer,
            "trend_ids": [t["trend_id"] for t in retrieved], "follow_ups": structured["follow_ups"],
            "token_usage": {"input_tokens": final_usage["input_tokens"],
                             "output_tokens": final_usage["output_tokens"],
                             "total_tokens": final_usage["total_tokens"]},
            "created_at": now,
        }
        title = req.message[:60] if not req.conversation_id else "New chat"  # ignored on conflict — see SQL

        async with pool.acquire() as conn:
            await conn.execute(
                CONVERSATION_UPSERT_SQL,
                conversation_id, workspace_id, user_id, title, req.category_scope,
                [user_msg, assistant_msg], final_usage["total_tokens"],
            )

        yield sse("done", {
            "conversation_id": conversation_id,
            "so_what": structured["so_what"],
            "follow_ups": structured["follow_ups"],
            "trend_ids": [t["trend_id"] for t in retrieved],
            "token_usage": assistant_msg["token_usage"],
        })

    return StreamingResponse(stream(), media_type="text/event-stream")
