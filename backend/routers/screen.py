"""Public big-screen API endpoints."""

from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Query

from backend import services
from backend.db import check_databases_health

router = APIRouter(prefix="/api", tags=["screen"])


@router.get("/health")
def health_check() -> dict[str, Any]:
    """Liveness and dual-database connectivity check endpoint."""
    return check_databases_health()


@router.get("/screen")
def get_screen(
    target_date: date | None = Query(default=None, alias="date"),
) -> dict:
    """Return the big-screen display data for `date` (defaults to today)."""
    effective_date = target_date or date.today()
    return services.get_screen_data(effective_date)


@router.get("/config/public")
def get_public_config() -> dict:
    """Return public display configuration."""
    return services.get_public_config()
