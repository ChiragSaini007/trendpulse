"""Generate Report — Professional/Enterprise feature (TIER_FEATURES.report_generation).

Pipeline: real trend retrieval (get_trends_metric_sorted — the same function chat.py and
public_api.py use) -> GPT-4o synthesis (consumes tokens, deducted via the same
token_counter.deduct_usage chat.py calls) -> Gamma generation kicked off async, polled on read.

Requires GAMMA_API_KEY (app/services/gamma_client.py) — returns 503 if unset, so every other
part of this feature (gating, retrieval, synthesis, token accounting, report history) is fully
functional and testable before that credential exists.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.config import settings
from app.models.taxonomy import CATEGORY_NAMES
from app.models.workspace import TIER_FEATURES
from app.security.clerk_auth import require_workspace_member, require_same_workspace
from app.services import gamma_client
from app.services.gamma_client import GammaError, GammaNotConfigured
from app.services.db import get_pool
from app.services.hybrid_search import get_trends_metric_sorted
from app.services.report_synthesis import synthesize_report_content
from app.services.token_counter import LimitHit, check_budget, deduct_usage, limit_hit_response

router = APIRouter(prefix="/api/reports", tags=["reports"])


class GenerateReportRequest(BaseModel):
    title: str | None = None
    category_scope: list[str]
    lifecycle_stage_scope: list[str] = []
    audience: str | None = None
    tone: str | None = None
    format: str = "document"  # "document" | "presentation"


def _allowed_categories(workspace: dict) -> list[str]:
    if workspace["tier"] == "enterprise":
        return CATEGORY_NAMES
    return list(set((workspace["unlocked_categories"] or []) + (workspace["extra_categories"] or [])))


@router.post("/generate")
async def generate_report(req: GenerateReportRequest, current_user: dict = Depends(require_workspace_member)):
    workspace_id = current_user["workspace_id"]
    user_id = current_user["user_id"]
    if req.format not in ("document", "presentation"):
        raise HTTPException(400, "format must be 'document' or 'presentation'")
    if not req.category_scope:
        raise HTTPException(400, "category_scope must include at least one category")

    pool = await get_pool()
    async with pool.acquire() as conn:
        workspace = await conn.fetchrow(
            "SELECT tier, unlocked_categories, extra_categories, brand_name, brand_tagline, brand_tone "
            "FROM workspaces WHERE workspace_id = $1",
            workspace_id,
        )
    if workspace is None:
        raise HTTPException(404, "Workspace not found")
    if not TIER_FEATURES[workspace["tier"]]["report_generation"]:
        raise HTTPException(403, "Report generation requires the Professional or Enterprise plan")
    if not settings.gamma_api_key:
        raise HTTPException(503, "Report generation isn't configured yet — ask your admin to add a Gamma API key")

    allowed = _allowed_categories(workspace)
    invalid = [c for c in req.category_scope if c not in allowed]
    if invalid:
        raise HTTPException(403, f"Categories not in your plan: {invalid}")

    try:
        await check_budget(workspace_id)
    except LimitHit as e:
        raise HTTPException(429, limit_hit_response(e.dimension))

    trends: list[dict] = []
    for category in req.category_scope:
        trends += await get_trends_metric_sorted("post_count", allowed, category, top_k=15)
    if req.lifecycle_stage_scope:
        trends = [t for t in trends if t["lifecycle_stage"] in req.lifecycle_stage_scope]

    tone = req.tone or workspace["brand_tone"]
    input_text, usage = await synthesize_report_content(
        trends, req.format, workspace["brand_name"], workspace["brand_tagline"], tone, req.audience,
    )
    # Real OpenAI cost has now been incurred — deduct before touching Gamma, and keep going even
    # if the Gamma call below fails, so a Gamma-side failure still shows up as a real row (with
    # the error) in report history rather than a vanished toast with tokens spent for nothing.
    await deduct_usage(workspace_id, user_id, usage["total_tokens"])
    # Also log to usage_logs (source='report') so this shows up in the Usage page's daily-tokens
    # chart and "top queries by cost" list, same as chat/api_key/mcp — deduct_usage alone only
    # updates the workspace's running total, not the per-query breakdown those views read from.
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO usage_logs (log_id, workspace_id, user_id, query_text, source, "
            "input_tokens, output_tokens, total_tokens) VALUES ($1, $2, $3, $4, 'report', $5, $6, $7)",
            str(uuid.uuid4()), workspace_id, user_id, f"Report: {', '.join(req.category_scope)}",
            usage["input_tokens"], usage["output_tokens"], usage["total_tokens"],
        )

    title = req.title or f"Trend Report — {', '.join(req.category_scope)}"
    theme_id = await gamma_client.match_theme(tone, workspace["brand_name"])
    card_split = "inputTextBreaks" if req.format == "presentation" else None

    try:
        generation_id = await gamma_client.create_generation(
            input_text, req.format, title=title, theme_id=theme_id,
            tone=tone, audience=req.audience, card_split=card_split,
        )
        status, gamma_generation_id, error = "pending", generation_id, None
    except (GammaNotConfigured, GammaError) as e:
        status, gamma_generation_id, error = "failed", None, str(e)

    report_id = str(uuid.uuid4())
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO reports (report_id, workspace_id, created_by, title, format, category_scope, "
            "lifecycle_stage_scope, audience, tone, status, gamma_generation_id, error, "
            "input_tokens, output_tokens, total_tokens) "
            "VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15)",
            report_id, workspace_id, user_id, title, req.format, req.category_scope,
            req.lifecycle_stage_scope, req.audience, req.tone, status, gamma_generation_id, error,
            usage["input_tokens"], usage["output_tokens"], usage["total_tokens"],
        )
    return {"report_id": report_id, "status": status, "error": error}


@router.get("/{workspace_id}")
async def list_reports(workspace_id: str, current_user: dict = Depends(require_workspace_member)):
    require_same_workspace(current_user, workspace_id)
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT * FROM reports WHERE workspace_id = $1 ORDER BY created_at DESC", workspace_id
        )
    return {"reports": [dict(r) for r in rows]}


@router.get("/{workspace_id}/{report_id}")
async def get_report(workspace_id: str, report_id: str, current_user: dict = Depends(require_workspace_member)):
    require_same_workspace(current_user, workspace_id)
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM reports WHERE report_id = $1 AND workspace_id = $2", report_id, workspace_id
        )
    if row is None:
        raise HTTPException(404, "Report not found")
    report = dict(row)

    if report["status"] == "pending" and report["gamma_generation_id"]:
        try:
            gamma_status = await gamma_client.get_generation_status(report["gamma_generation_id"])
        except (GammaNotConfigured, GammaError):
            return report  # leave as pending — a transient Gamma-side read failure shouldn't fail the poll
        if gamma_status["status"] in ("completed", "failed"):
            new_status = "ready" if gamma_status["status"] == "completed" else "failed"
            async with pool.acquire() as conn:
                await conn.execute(
                    "UPDATE reports SET status = $2, gamma_url = $3, export_url = $4, error = $5 "
                    "WHERE report_id = $1",
                    report_id, new_status, gamma_status["gamma_url"], gamma_status["export_url"], gamma_status["error"],
                )
            report.update(
                status=new_status, gamma_url=gamma_status["gamma_url"],
                export_url=gamma_status["export_url"], error=gamma_status["error"],
            )
    return report
