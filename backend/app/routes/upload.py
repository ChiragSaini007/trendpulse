from fastapi import APIRouter, Depends, UploadFile, File

from app.ingest.csv_ingest import ingest_csv
from app.security.clerk_auth import require_workspace_member, require_owner
from app.services.db import get_pool

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.post("/upload/submit")
async def upload_csv(file: UploadFile = File(...), current_user: dict = Depends(require_workspace_member)):
    # NOT bare POST /admin/upload — the frontend page lives at that exact path (GET), and
    # Vercel Services' /admin/(.*) rewrite would otherwise swallow it entirely, since the
    # rewrite is path-prefix-based, not HTTP-method-aware. Same rule as the /workspace and
    # /api-keys route notes: every backend path under a prefix shared with a frontend page
    # needs a segment the frontend page itself doesn't use.
    #
    # Auth note: there's no platform-level "staff admin" role yet (only per-workspace
    # owner/analyst/viewer), so this is gated to workspace owners as the closest available
    # stand-in — a real improvement over the pre-auth version, which trusted a client-supplied
    # `uploaded_by` form field with zero verification, but still not a perfect model: any
    # workspace owner can currently ingest trend data that's visible platform-wide (`trends`
    # isn't workspace-scoped). A dedicated staff-admin flag is the correct follow-up.
    require_owner(current_user)
    content = await file.read()
    report = await ingest_csv(content, current_user["email"] or current_user["user_id"], file.filename or "upload.csv")
    return report


@router.get("/upload/history")
async def upload_history(limit: int = 20, current_user: dict = Depends(require_workspace_member)):
    require_owner(current_user)
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            'SELECT upload_id, filename, uploaded_by, "timestamp", status, ingested, updated, '
            "skipped, skip_reasons FROM upload_history ORDER BY \"timestamp\" DESC LIMIT $1",
            limit,
        )
    return {"uploads": [dict(r) for r in rows]}
