"""Billing & upgrade — build order step 13 (`/billing`).

No payment gateway credentials were provided, so purchases (plan upgrades, token top-ups) are
mocked: they succeed immediately and write a real `invoices` row, rather than going through an
actual charge. Swapping in a real gateway (Razorpay is the natural fit for INR pricing) later
only touches this file — the data model (tier, token_top_up_balance, invoices) is already real.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.models.taxonomy import CATEGORY_NAMES
from app.models.workspace import (
    TIER_LIMITS,
    TIER_PRICING_INR,
    TIER_FEATURES,
    TIER_SEAT_LIMITS,
    EXTRA_CATEGORY_PRICE_INR,
    TOKEN_TOP_UP_PACKS,
)
from app.security.clerk_auth import require_workspace_member, require_same_workspace, require_owner
from app.services.db import get_pool

router = APIRouter(prefix="/api/billing", tags=["billing"])


class UpgradeRequest(BaseModel):
    tier: str


class TopUpRequest(BaseModel):
    pack: str  # "500k" | "2m"


class ExtraCategoryRequest(BaseModel):
    category: str


@router.get("/{workspace_id}")
async def get_billing(workspace_id: str, current_user: dict = Depends(require_workspace_member)):
    require_same_workspace(current_user, workspace_id)
    pool = await get_pool()
    async with pool.acquire() as conn:
        workspace = await conn.fetchrow(
            "SELECT tier, extra_categories, token_top_up_balance FROM workspaces WHERE workspace_id = $1",
            workspace_id,
        )
        if workspace is None:
            raise HTTPException(404, "Workspace not found")
        invoices = await conn.fetch(
            "SELECT invoice_id, description, amount_inr, kind, status, created_at "
            "FROM invoices WHERE workspace_id = $1 ORDER BY created_at DESC LIMIT 25",
            workspace_id,
        )

    def _plan(tier: str) -> dict:
        return {
            **TIER_LIMITS[tier],
            **TIER_PRICING_INR[tier],
            "features": TIER_FEATURES[tier],
            "seat_limit": TIER_SEAT_LIMITS[tier],
        }

    return {
        "current_tier": workspace["tier"],
        "current_plan": _plan(workspace["tier"]),
        "plans": {tier: _plan(tier) for tier in TIER_LIMITS},
        "extra_categories": workspace["extra_categories"],
        "extra_category_price_inr": EXTRA_CATEGORY_PRICE_INR,
        "token_top_up_balance": workspace["token_top_up_balance"],
        "token_top_up_packs": TOKEN_TOP_UP_PACKS,
        "invoices": [dict(i) for i in invoices],
    }


@router.post("/{workspace_id}/upgrade")
async def upgrade_plan(workspace_id: str, req: UpgradeRequest, current_user: dict = Depends(require_workspace_member)):
    require_same_workspace(current_user, workspace_id)
    require_owner(current_user)
    if req.tier not in TIER_LIMITS:
        raise HTTPException(400, f"Unknown tier: {req.tier}")

    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("UPDATE workspaces SET tier = $2 WHERE workspace_id = $1", workspace_id, req.tier)
            await conn.execute(
                "INSERT INTO invoices (invoice_id, workspace_id, description, amount_inr, kind) "
                "VALUES ($1, $2, $3, $4, 'plan_upgrade')",
                str(uuid.uuid4()), workspace_id, f"Upgrade to {req.tier.capitalize()}",
                TIER_PRICING_INR[req.tier]["monthly_price"],
            )
    return {"tier": req.tier}


@router.post("/{workspace_id}/top-up")
async def purchase_top_up(workspace_id: str, req: TopUpRequest, current_user: dict = Depends(require_workspace_member)):
    require_same_workspace(current_user, workspace_id)
    require_owner(current_user)
    if req.pack not in TOKEN_TOP_UP_PACKS:
        raise HTTPException(400, f"Unknown pack: {req.pack}")
    pack = TOKEN_TOP_UP_PACKS[req.pack]

    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                "UPDATE workspaces SET token_top_up_balance = token_top_up_balance + $2 WHERE workspace_id = $1",
                workspace_id, pack["tokens"],
            )
            await conn.execute(
                "INSERT INTO invoices (invoice_id, workspace_id, description, amount_inr, kind) "
                "VALUES ($1, $2, $3, $4, 'token_top_up')",
                str(uuid.uuid4()), workspace_id, f"{pack['tokens']:,} token top-up", pack["price_inr"],
            )
    return {"added_tokens": pack["tokens"]}


@router.post("/{workspace_id}/extra-category")
async def purchase_extra_category(workspace_id: str, req: ExtraCategoryRequest, current_user: dict = Depends(require_workspace_member)):
    require_same_workspace(current_user, workspace_id)
    require_owner(current_user)
    if req.category not in CATEGORY_NAMES:
        raise HTTPException(400, f"Unknown category: {req.category}")

    pool = await get_pool()
    async with pool.acquire() as conn:
        workspace = await conn.fetchrow(
            "SELECT unlocked_categories, extra_categories FROM workspaces WHERE workspace_id = $1", workspace_id
        )
        if req.category in (workspace["unlocked_categories"] or []) or req.category in (workspace["extra_categories"] or []):
            raise HTTPException(409, "Category already unlocked")

        updated = list(workspace["extra_categories"] or []) + [req.category]
        async with conn.transaction():
            await conn.execute(
                "UPDATE workspaces SET extra_categories = $2 WHERE workspace_id = $1", workspace_id, updated
            )
            await conn.execute(
                "INSERT INTO invoices (invoice_id, workspace_id, description, amount_inr, kind) "
                "VALUES ($1, $2, $3, $4, 'extra_category')",
                str(uuid.uuid4()), workspace_id, f"Extra category: {req.category}", EXTRA_CATEGORY_PRICE_INR,
            )
    return {"extra_categories": updated}
