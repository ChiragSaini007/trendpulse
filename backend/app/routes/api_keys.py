"""API key management — build order step 11 (`/api-keys`)."""

import hashlib
import secrets
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.db import get_pool

router = APIRouter(prefix="/api/api-keys", tags=["api-keys"])


class CreateApiKeyRequest(BaseModel):
    workspace_id: str
    name: str
    created_by: str
    rate_limit_per_minute: int | None = None
    is_mcp_key: bool = False


def _hash_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


@router.post("/create")
async def create_api_key(req: CreateApiKeyRequest):
    # NOT bare POST /api-keys — see the note in workspace.py::create_workspace on why every
    # backend route under a prefix shared with a frontend page needs a trailing segment.
    raw_key = f"tp_{'mcp' if req.is_mcp_key else 'live'}_{secrets.token_urlsafe(32)}"
    key_id = str(uuid.uuid4())
    prefix = raw_key[:14] + "…"

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO api_keys (key_id, workspace_id, name, hashed_key, key_prefix, "
            "rate_limit_per_minute, is_mcp_key, created_by) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)",
            key_id, req.workspace_id, req.name, _hash_key(raw_key), prefix,
            req.rate_limit_per_minute, req.is_mcp_key, req.created_by,
        )

    # The raw key is returned exactly once — only the hash is stored, so this response is the
    # only moment the caller can see it.
    return {"key_id": key_id, "name": req.name, "key": raw_key, "key_prefix": prefix}


@router.get("/{workspace_id}")
async def list_api_keys(workspace_id: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT key_id, name, key_prefix, rate_limit_per_minute, is_mcp_key, last_used_at, "
            "revoked, created_at, created_by FROM api_keys WHERE workspace_id = $1 ORDER BY created_at DESC",
            workspace_id,
        )
    return {"keys": [dict(r) for r in rows]}


@router.delete("/{key_id}")
async def revoke_api_key(key_id: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute("UPDATE api_keys SET revoked = true WHERE key_id = $1", key_id)
    if result == "UPDATE 0":
        raise HTTPException(404, "API key not found")
    return {"revoked": key_id}
