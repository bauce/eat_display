"""FastAPI entrypoint serving API routes and compiled React frontend assets."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import FRONTEND_DIST_DIR
from backend.db import init_db
from backend.routers.admin import router as admin_router
from backend.routers.screen import router as screen_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize extension tables and default config on startup."""
    init_db()
    yield


app = FastAPI(title="特殊用餐信息展示大屏", lifespan=lifespan)

app.include_router(screen_router)
app.include_router(admin_router)

assets_dir = FRONTEND_DIST_DIR / "assets"
if assets_dir.is_dir():
    app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")


@app.get("/{full_path:path}")
def serve_spa(full_path: str):
    """Serve frontend SPA index.html for non-API routes."""
    if full_path.startswith("api/") or full_path == "api":
        raise HTTPException(status_code=404, detail="Not Found")

    candidate = FRONTEND_DIST_DIR / full_path
    if full_path and candidate.is_file():
        return FileResponse(str(candidate))

    index_file = FRONTEND_DIST_DIR / "index.html"
    if index_file.is_file():
        return FileResponse(str(index_file))

    return {
        "message": "Frontend build not found yet. Run npm run build in frontend/.",
        "api_docs": "/docs",
    }
