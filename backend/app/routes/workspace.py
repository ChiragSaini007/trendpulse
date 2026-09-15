"""Workspace & team management — build order step 8.

No email-sending service is configured (no SendGrid/Postmark/etc. credentials provided), so
"inviting" a member directly provisions their user row rather than sending a real invite email —
documented in product.md. Real email delivery is a drop-in addition once a provider is chosen
(Clerk Organizations' native invite flow is the natural fit — see tech.md).

`workspaces.members` (jsonb) and `users.workspace_id`/`role` are two views of the same
membership fact — kept in sync in every route here rather than treating one as a cache of the
other, since both are queried directly elsewhere (the chat route reads `users.role` implicitly
via workspace lookups; the workspace page reads `workspaces.members` for the member list).

Every route here derives identity from a verified Clerk session (`get_current_user` /
`require_workspace_member`), not from client-supplied fields — see security/clerk_auth.py for
why that matters.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.models.taxonomy import CATEGORY_NAMES
from app.models.workspace import TIER_LIMITS, TIER_SEAT_LIMITS
from app.security.clerk_auth import get_current_user, require_workspace_member, require_same_workspace, require_owner
from app.services.db import get_pool

router = APIRouter(prefix="/api/workspace", tags=["workspace"])


class CreateWorkspaceRequest(BaseModel):
    name: str
    company: str
    initial_categories: list[str]
    tier: str = "starter"


class InviteMemberRequest(BaseModel):
    email: str
    role: str  # analyst | viewer


class UpdateRoleRequest(BaseModel):
    role: str


class UpdateBrandRequest(BaseModel):
    brand_name: str | None = None
    brand_tagline: str | None = None
    brand_tone: str | None = None


def _member_list_from_row(members: list[dict]) -> list[dict]:
    return members or []


@router.post("/create")
async def create_workspace(req: CreateWorkspaceRequest, current_user: dict = Depends(get_current_user)):
    # NOT a bare POST /workspace: Vercel Services routes bare /workspace (no trailing segment)
    # to the frontend page of the same name (same pattern as /chat's page vs /chat/message API
    # — see vercel.json). Every backend route under a prefix that's also a frontend page path
    # must have a path segment after the prefix, or it gets silently swallowed by the frontend
    # rewrite instead of reaching this router.
    if current_user["workspace_id"] is not None:
        raise HTTPException(409, "You already belong to a workspace")
    if req.tier not in TIER_LIMITS:
        raise HTTPException(400, f"Unknown tier: {req.tier}")
    limit = TIER_LIMITS[req.tier]["category_count"]
    if limit is not None and len(req.initial_categories) > limit:
        raise HTTPException(400, f"{req.tier} tier allows up to {limit} categories")
    invalid = [c for c in req.initial_categories if c not in CATEGORY_NAMES]
    if invalid:
        raise HTTPException(400, f"Unknown categories: {invalid}")

    owner_user_id = current_user["user_id"]
    # current_user["email"] is already populated by get_current_user for every path
    # (DB row, pending-invite reconciliation, or brand-new user) — no need to re-fetch.
    owner_email = current_user["email"]

    workspace_id = str(uuid.uuid4())
    member = {"user_id": owner_user_id, "email": owner_email, "role": "owner"}

    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                "INSERT INTO workspaces (workspace_id, name, company, tier, unlocked_categories, members) "
                "VALUES ($1, $2, $3, $4, $5, $6::jsonb)",
                workspace_id, req.name, req.company, req.tier, req.initial_categories, [member],
            )
            await conn.execute(
                "INSERT INTO users (user_id, email, workspace_id, role) VALUES ($1, $2, $3, 'owner') "
                "ON CONFLICT (user_id) DO UPDATE SET workspace_id = EXCLUDED.workspace_id, role = 'owner'",
                owner_user_id, owner_email, workspace_id,
            )
    return {"workspace_id": workspace_id}


@router.get("/{workspace_id}")
async def get_workspace(workspace_id: str, current_user: dict = Depends(require_workspace_member)):
    require_same_workspace(current_user, workspace_id)
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM workspaces WHERE workspace_id = $1", workspace_id)
    if row is None:
        raise HTTPException(404, "Workspace not found")
    data = dict(row)
    data["members"] = _member_list_from_row(data.get("members"))
    limits = TIER_LIMITS[data["tier"]]
    data["query_limit"] = limits["query_limit"]
    data["token_budget"] = limits["token_budget"]
    data["category_count_limit"] = limits["category_count"]
    data["seat_limit"] = TIER_SEAT_LIMITS[data["tier"]]
    return data


@router.patch("/{workspace_id}/brand")
async def update_brand(workspace_id: str, req: UpdateBrandRequest, current_user: dict = Depends(require_workspace_member)):
    # Feeds Generate Report (routes/reports.py) — brand tone steers the GPT-written content and
    # picks the closest-matching Gamma theme for every report this workspace generates.
    require_same_workspace(current_user, workspace_id)
    require_owner(current_user)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE workspaces SET brand_name = $2, brand_tagline = $3, brand_tone = $4 WHERE workspace_id = $1",
            workspace_id, req.brand_name, req.brand_tagline, req.brand_tone,
        )
    return {"brand_name": req.brand_name, "brand_tagline": req.brand_tagline, "brand_tone": req.brand_tone}


@router.post("/{workspace_id}/invite")
async def invite_member(workspace_id: str, req: InviteMemberRequest, current_user: dict = Depends(require_workspace_member)):
    require_same_workspace(current_user, workspace_id)
    require_owner(current_user)
    if req.role not in ("analyst", "viewer"):
        raise HTTPException(400, "role must be analyst or viewer")

    pool = await get_pool()
    async with pool.acquire() as conn:
        workspace = await conn.fetchrow("SELECT members, tier FROM workspaces WHERE workspace_id = $1", workspace_id)
        if workspace is None:
            raise HTTPException(404, "Workspace not found")

        existing_member = next((m for m in (workspace["members"] or []) if m["email"] == req.email), None)
        if existing_member:
            raise HTTPException(409, "This email is already a member")

        seat_limit = TIER_SEAT_LIMITS[workspace["tier"]]
        current_seats = len(workspace["members"] or [])
        if seat_limit is not None and current_seats >= seat_limit:
            raise HTTPException(
                403,
                f"This workspace is at its {seat_limit}-seat limit for the {workspace['tier'].capitalize()} plan — "
                "upgrade or remove a member first",
            )

        # The invited person doesn't have a Clerk account yet in this simplified (no real
        # email/invite-acceptance flow) version — they're provisioned with a placeholder id
        # that gets reconciled to their real Clerk user_id the first time they actually sign
        # in with this email. See tech.md: Clerk Organizations' native invite flow is the
        # documented upgrade path that removes this placeholder-reconciliation step entirely.
        new_user_id = f"pending_{uuid.uuid4()}"
        new_member = {"user_id": new_user_id, "email": req.email, "role": req.role}
        members = _member_list_from_row(workspace["members"]) + [new_member]

        async with conn.transaction():
            await conn.execute(
                "UPDATE workspaces SET members = $2::jsonb WHERE workspace_id = $1", workspace_id, members
            )
            await conn.execute(
                "INSERT INTO users (user_id, email, workspace_id, role) VALUES ($1, $2, $3, $4)",
                new_user_id, req.email, workspace_id, req.role,
            )
    return {"user_id": new_user_id, "email": req.email, "role": req.role}


@router.patch("/{workspace_id}/member/{member_user_id}")
async def update_member_role(workspace_id: str, member_user_id: str, req: UpdateRoleRequest, current_user: dict = Depends(require_workspace_member)):
    require_same_workspace(current_user, workspace_id)
    require_owner(current_user)
    if req.role not in ("owner", "analyst", "viewer"):
        raise HTTPException(400, "Invalid role")

    pool = await get_pool()
    async with pool.acquire() as conn:
        workspace = await conn.fetchrow("SELECT members FROM workspaces WHERE workspace_id = $1", workspace_id)
        if workspace is None:
            raise HTTPException(404, "Workspace not found")

        members = _member_list_from_row(workspace["members"])
        target = next((m for m in members if m["user_id"] == member_user_id), None)
        if not target:
            raise HTTPException(404, "Member not found")
        target["role"] = req.role

        async with conn.transaction():
            await conn.execute(
                "UPDATE workspaces SET members = $2::jsonb WHERE workspace_id = $1", workspace_id, members
            )
            await conn.execute("UPDATE users SET role = $2 WHERE user_id = $1", member_user_id, req.role)
    return {"user_id": member_user_id, "role": req.role}


@router.delete("/{workspace_id}/member/{member_user_id}")
async def remove_member(workspace_id: str, member_user_id: str, current_user: dict = Depends(require_workspace_member)):
    require_same_workspace(current_user, workspace_id)
    require_owner(current_user)
    if member_user_id == current_user["user_id"]:
        raise HTTPException(400, "The owner can't remove themselves")

    pool = await get_pool()
    async with pool.acquire() as conn:
        workspace = await conn.fetchrow("SELECT members FROM workspaces WHERE workspace_id = $1", workspace_id)
        if workspace is None:
            raise HTTPException(404, "Workspace not found")

        members = [m for m in _member_list_from_row(workspace["members"]) if m["user_id"] != member_user_id]

        async with conn.transaction():
            await conn.execute(
                "UPDATE workspaces SET members = $2::jsonb WHERE workspace_id = $1", workspace_id, members
            )
            await conn.execute("UPDATE users SET workspace_id = NULL WHERE user_id = $1", member_user_id)
    return {"removed": member_user_id}
