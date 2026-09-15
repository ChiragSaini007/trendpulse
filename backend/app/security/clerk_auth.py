"""Clerk session verification for the FastAPI backend.

Clerk's official SDKs don't cover Python/FastAPI, so this follows Clerk's documented manual
JWT verification approach (https://clerk.com/docs/backend-requests/manual-jwt): verify the
RS256 signature against the instance's JWKS, then check exp/nbf/iss. The JWKS URL is derived
from the publishable key (base64-decoded prefix -> Frontend API domain -> JWKS at
`/.well-known/jwks.json`) rather than hardcoded, so it stays correct if the Clerk instance ever
changes.

SECURITY NOTE — this is the fix for a real gap in the pre-auth version of this backend: every
route used to trust a client-supplied `workspace_id`/`user_id` in the request body with zero
verification, meaning any caller could claim to be any user. Every route now derives identity
from a verified Clerk session via `get_current_user`/`require_workspace_member` instead.
"""

import base64
import ssl

import certifi
import httpx
import jwt
from fastapi import Depends, Header, HTTPException
from jwt import PyJWKClient

from app.config import settings
from app.services.db import get_pool

_jwks_client: PyJWKClient | None = None
_frontend_api_domain: str | None = None

# Origins allowed to present a session token, checked against the token's `azp` claim when
# present (Clerk omits `azp` for some token configurations, in which case this is skipped —
# the signature/exp/iss checks already establish authenticity).
ALLOWED_ORIGINS = {
    "http://localhost:3000",
    "https://trendpulse-sooty.vercel.app",
}


def _get_frontend_api_domain() -> str:
    global _frontend_api_domain
    if _frontend_api_domain is None:
        key = settings.clerk_publishable_key
        if not key or not key.startswith(("pk_test_", "pk_live_")):
            raise RuntimeError("CLERK_PUBLISHABLE_KEY is missing or malformed")
        encoded = key.split("_", 2)[2]
        padded = encoded + "=" * (-len(encoded) % 4)
        _frontend_api_domain = base64.b64decode(padded).decode("utf-8").rstrip("$")
    return _frontend_api_domain


def _get_jwks_client() -> PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        domain = _get_frontend_api_domain()
        # Explicit certifi-backed SSL context: PyJWKClient uses stdlib urllib, which on some
        # Python installs (notably python.org builds on macOS) doesn't pick up a usable CA
        # bundle by default and fails with CERTIFICATE_VERIFY_FAILED. Passing one explicitly
        # is portable across dev machines and deployment environments alike, rather than
        # depending on a one-time local "Install Certificates.command" fix.
        ssl_context = ssl.create_default_context(cafile=certifi.where())
        _jwks_client = PyJWKClient(
            f"https://{domain}/.well-known/jwks.json", ssl_context=ssl_context
        )
    return _jwks_client


def verify_clerk_session_token(token: str) -> dict:
    """Raises jwt.PyJWTError (or a subclass) on any verification failure."""
    jwks_client = _get_jwks_client()
    signing_key = jwks_client.get_signing_key_from_jwt(token)
    domain = _get_frontend_api_domain()

    claims = jwt.decode(
        token,
        signing_key.key,
        algorithms=["RS256"],
        issuer=f"https://{domain}",
        options={"verify_aud": False},  # Clerk session tokens don't set a standard `aud`
    )

    azp = claims.get("azp")
    if azp and azp not in ALLOWED_ORIGINS:
        raise jwt.InvalidTokenError(f"Unrecognized azp origin: {azp}")

    return claims


async def fetch_clerk_user_email(clerk_user_id: str) -> str:
    """Called only on first login (no local `users` row yet) — the default Clerk session
    token doesn't carry email by default, so it's fetched from the Backend API once, at
    workspace-creation time, rather than trusting an unverifiable client-supplied value."""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"https://api.clerk.com/v1/users/{clerk_user_id}",
            headers={"Authorization": f"Bearer {settings.clerk_secret_key}"},
            timeout=10,
        )
    response.raise_for_status()
    data = response.json()
    emails = data.get("email_addresses") or []
    if not emails:
        return ""
    primary_id = data.get("primary_email_address_id")
    primary = next((e for e in emails if e["id"] == primary_id), emails[0])
    return primary.get("email_address", "")


async def get_current_user(authorization: str | None = Header(None)) -> dict:
    """Verifies the session and returns the caller's identity. `workspace_id`/`role` are
    None when the Clerk user has no local `users` row yet (first login, needs onboarding)."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing or malformed Authorization header")
    token = authorization.removeprefix("Bearer ").strip()

    try:
        claims = verify_clerk_session_token(token)
    except jwt.PyJWTError as exc:
        raise HTTPException(401, f"Invalid or expired session: {exc}")

    clerk_user_id = claims["sub"]

    pool = await get_pool()
    async with pool.acquire() as conn:
        user = await conn.fetchrow(
            "SELECT user_id, email, workspace_id, role, suspended FROM users WHERE user_id = $1",
            clerk_user_id,
        )

    if user is None:
        # No row for this real Clerk user_id — either a genuinely new user, or someone who was
        # invited (routes/workspace.py::invite_member provisions a "pending_<uuid>" placeholder
        # row keyed by email, since they don't have a Clerk account yet at invite time). Check
        # for that placeholder by email before treating them as needing onboarding — otherwise
        # an invited member's first real sign-in would silently orphan the invite and send them
        # through workspace creation instead of joining the workspace they were invited to.
        email = await fetch_clerk_user_email(clerk_user_id)
        if email:
            async with pool.acquire() as conn:
                pending = await conn.fetchrow(
                    "SELECT user_id, workspace_id, role FROM users WHERE email = $1 AND user_id LIKE 'pending\\_%' ESCAPE '\\'",
                    email,
                )
                if pending is not None:
                    await conn.execute(
                        "UPDATE users SET user_id = $2 WHERE user_id = $1", pending["user_id"], clerk_user_id
                    )
                    await conn.execute(
                        "UPDATE workspaces SET members = "
                        "(SELECT jsonb_agg(CASE WHEN m->>'user_id' = $2 THEN jsonb_set(m, '{user_id}', to_jsonb($3::text)) ELSE m END) "
                        " FROM jsonb_array_elements(members) m) "
                        "WHERE workspace_id = $1",
                        pending["workspace_id"], pending["user_id"], clerk_user_id,
                    )
                    return {
                        "user_id": clerk_user_id, "email": email,
                        "workspace_id": pending["workspace_id"], "role": pending["role"],
                    }
        return {"user_id": clerk_user_id, "email": email, "workspace_id": None, "role": None}
    if user["suspended"]:
        raise HTTPException(403, "This account has been suspended.")

    return {
        "user_id": user["user_id"],
        "email": user["email"],
        "workspace_id": user["workspace_id"],
        "role": user["role"],
    }


async def require_workspace_member(current_user: dict = Depends(get_current_user)) -> dict:
    """Use for any route that needs an existing workspace — raises 409 (not 403: the caller
    is authenticated, they just haven't finished onboarding) if they don't have one yet."""
    if current_user["workspace_id"] is None:
        raise HTTPException(409, "Complete workspace onboarding first")
    return current_user


def require_same_workspace(current_user: dict, workspace_id: str) -> None:
    """Call at the top of any route taking `workspace_id` as a path param — without this, an
    authenticated user could read/mutate a workspace that isn't theirs just by changing the
    path param, since verifying the session alone only proves *who* they are, not which
    workspace they're allowed to touch."""
    if current_user["workspace_id"] != workspace_id:
        raise HTTPException(403, "You don't have access to this workspace")


def require_owner(current_user: dict) -> None:
    if current_user["role"] != "owner":
        raise HTTPException(403, "Only the workspace owner can do this")
