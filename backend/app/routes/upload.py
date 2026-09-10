from fastapi import APIRouter, UploadFile, File, Form

from app.ingest.csv_ingest import ingest_csv
from app.services.db import get_pool

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/upload")
async def upload_csv(file: UploadFile = File(...), uploaded_by: str = Form(...)):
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
