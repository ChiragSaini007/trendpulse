from fastapi import APIRouter, UploadFile, File, Form

from app.ingest.csv_ingest import ingest_csv
from app.services.db import get_pool

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.post("/upload/submit")
async def upload_csv(file: UploadFile = File(...), uploaded_by: str = Form(...)):
    # NOT bare POST /admin/upload — the frontend page lives at that exact path (GET), and
    # Vercel Services' /admin/(.*) rewrite would otherwise swallow it entirely, since the
    # rewrite is path-prefix-based, not HTTP-method-aware. Same rule as the /workspace and
    # /api-keys route notes: every backend path under a prefix shared with a frontend page
    # needs a segment the frontend page itself doesn't use.
    content = await file.read()
    report = await ingest_csv(content, uploaded_by, file.filename or "upload.csv")
    return report


@router.get("/upload/history")
async def upload_history(limit: int = 20):
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            'SELECT upload_id, filename, uploaded_by, "timestamp", status, ingested, updated, '
            "skipped, skip_reasons FROM upload_history ORDER BY \"timestamp\" DESC LIMIT $1",
            limit,
        )
    return {"uploads": [dict(r) for r in rows]}
