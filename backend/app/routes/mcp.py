"""MCP connector support — build order step 12 (`/mcp`).

Scope note: this implements the reachability check the "Test connection" button needs and
reuses the same API-key-authenticated data path as `public_api.py` (`/v1/trends`) as the actual
data source an MCP-compatible client would call. It does not implement the full MCP JSON-RPC
transport (capability negotiation, SSE session handshake) — that's a protocol-adapter layer on
top of already-real data endpoints, not a data-layer concern, and is scoped out of this pass.
Documented in tech.md. The `/v1/trends` endpoints are fully real today for any HTTP client,
including a custom GPT action or a simple MCP server shim pointed at them.
"""

import hashlib

from fastapi import APIRouter, Header, HTTPException

from app.services.db import get_pool

router = APIRouter(prefix="/api/mcp", tags=["mcp"])


@router.get("/{workspace_id}/test")
async def test_connection(workspace_id: str, authorization: str | None = Header(None)):
    # Header(None), not a bare default — an undecorated parameter is read from the query
    # string by FastAPI, not the actual Authorization header. Found live: "Test connection"
    # always failed because the real header was never being read.
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Authorization header")
    raw_key = authorization.removeprefix("Bearer ").strip()
    hashed = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

    pool = await get_pool()
    async with pool.acquire() as conn:
        key_row = await conn.fetchrow(
            "SELECT workspace_id, revoked FROM api_keys WHERE hashed_key = $1 AND is_mcp_key = true", hashed
        )
    if key_row is None or key_row["revoked"] or key_row["workspace_id"] != workspace_id:
        raise HTTPException(401, "Invalid MCP key for this workspace")
    return {"status": "connected", "workspace_id": workspace_id}
