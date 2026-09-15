"""API key management — build order step 11 (`/api-keys`)."""

import hashlib
import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.security.clerk_auth import require_workspace_member, require_same_workspace
from app.services.db import get_pool

router = APIRouter(prefix="/api/api-keys", tags=["api-keys"])


class CreateApiKeyRequest(BaseModel):
    name: str
    rate_limit_per_minute: int | None = None
    is_mcp_key: bool = False


def _hash_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


@router.post("/create")
async def create_api_key(req: CreateApiKeyRequest, current_user: dict = Depends(require_workspace_member)):
    # NOT bare POST /api-keys — see the note in workspace.py::create_workspace on why every
    # backend route under a prefix shared with a frontend page needs a trailing segment.
    raw_key = f"tp_{'mcp' if req.is_mcp_key else 'live'}_{secrets.token_urlsafe(32)}"
    key_id = str(uuid.uuid4())
    prefix = raw_key[:14] + "…"

    pool = await get_pool()
    async with pool.acquire() as conn:
        # See public_api.py's matching runtime check and TIER_FEATURES for the source of truth.
        if not req.is_mcp_key:
            from app.models.workspace import TIER_FEATURES
            tier = await conn.fetchval("SELECT tier FROM workspaces WHERE workspace_id = $1", current_user["workspace_id"])
            if not TIER_FEATURES[tier]["api_access"]:
                raise HTTPException(403, "API access requires the Professional or Enterprise plan")
        await conn.execute(
            "INSERT INTO api_keys (key_id, workspace_id, name, hashed_key, key_prefix, "
            "rate_limit_per_minute, is_mcp_key, created_by) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)",
            key_id, current_user["workspace_id"], req.name, _hash_key(raw_key), prefix,
            req.rate_limit_per_minute, req.is_mcp_key, current_user["user_id"],
        )

    # The raw key is returned exactly once — only the hash is stored, so this response is the
    # only moment the caller can see it.
    return {"key_id": key_id, "name": req.name, "key": raw_key, "key_prefix": prefix}


@router.get("/{workspace_id}")
async def list_api_keys(workspace_id: str, current_user: dict = Depends(require_workspace_member)):
    require_same_workspace(current_user, workspace_id)
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT key_id, name, key_prefix, rate_limit_per_minute, is_mcp_key, last_used_at, "
            "revoked, created_at, created_by FROM api_keys WHERE workspace_id = $1 ORDER BY created_at DESC",
            workspace_id,
        )
    return {"keys": [dict(r) for r in rows]}


@router.delete("/{key_id}")
async def revoke_api_key(key_id: str, current_user: dict = Depends(require_workspace_member)):
    pool = await get_pool()
    async with pool.acquire() as conn:
        # Ownership check before revoking — the pre-auth version had no check at all here, so
        # any authenticated caller could revoke any workspace's key just by knowing/guessing
        # its UUID. Fetch-then-compare (not a single UPDATE...WHERE workspace_id=... — that
        # would return "0 rows updated" for both "key doesn't exist" and "key belongs to
        # someone else", which would incorrectly report 404 for a real permission failure).
        key = await conn.fetchrow("SELECT workspace_id FROM api_keys WHERE key_id = $1", key_id)
        if key is None:
            raise HTTPException(404, "API key not found")
        if key["workspace_id"] != current_user["workspace_id"]:
            raise HTTPException(403, "This key doesn't belong to your workspace")
        await conn.execute("UPDATE api_keys SET revoked = true WHERE key_id = $1", key_id)
    return {"revoked": key_id}
