from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.services.db import ensure_schema, close_pool
from app.routes import chat, upload, workspace, usage, api_keys, billing, public_api, mcp, me, reports, trend_images


@asynccontextmanager
async def lifespan(app: FastAPI):
    await ensure_schema()
    yield
    await close_pool()


app = FastAPI(title="TrendPulse API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(upload.router)
app.include_router(workspace.router)
app.include_router(usage.router)
app.include_router(api_keys.router)
app.include_router(billing.router)
app.include_router(public_api.router)
app.include_router(mcp.router)
app.include_router(me.router)
app.include_router(reports.router)
app.include_router(trend_images.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
