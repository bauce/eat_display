"""Pydantic schemas for request validation and API payloads."""

from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel, Field, field_validator


class RuleInput(BaseModel):
    """Single special-dining rule entry in ext_info."""

    id: int | None = None
    room_name: str = Field(..., min_length=1, max_length=50)
    eat_brief: str = Field(..., min_length=1, max_length=500)
    meal_breakfast: bool = False
    meal_lunch: bool = False
    meal_dinner: bool = False
    is_recurring: bool = False
    recur_weekdays: str | None = Field(default=None, max_length=20)
    start_date: date
    end_date: date | None = None
    is_enabled: bool = True

    @field_validator("room_name", "eat_brief")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("不能为空")
        return cleaned

    @field_validator("recur_weekdays")
    @classmethod
    def validate_weekdays(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        parts = [p.strip() for p in cleaned.split(",") if p.strip()]
        valid = {"1", "2", "3", "4", "5", "6", "7"}
        if any(p not in valid for p in parts):
            raise ValueError("星期格式应为 1-7 的逗号分隔数字，如 1,3,5")
        ordered = sorted(set(parts), key=int)
        return ",".join(ordered)


class SaveRecordRulesRequest(BaseModel):
    """Replace all ext_info rules belonging to a specific hq_wy_special_records row."""

    rules: list[RuleInput] = Field(..., min_length=1, max_length=20)


class ClearRoomRequest(BaseModel):
    """Request to clear a room (resident departed)."""

    remark: str | None = Field(default="人员已离开", max_length=200)


class RestoreRoomRequest(BaseModel):
    """Request to restore a previously cleared room."""

    re_enable_rules: bool = True


class LoginRequest(BaseModel):
    """Admin login credentials."""

    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=1, max_length=100)


class ConfigUpdateRequest(BaseModel):
    """Update editable system display and admin configuration keys."""

    screen_title: str | None = Field(default=None, min_length=1, max_length=100)
    refresh_interval_sec: int | None = Field(default=None, ge=5, le=600)
    default_admin_days: int | None = Field(default=None, ge=1, le=365)
    show_unconfigured_on_screen: bool | None = None
    screen_theme: str | None = Field(default=None, pattern="^(dark|light|system)$")
    screen_font_scale: float | None = Field(default=None, ge=0.75, le=1.6)
    screen_display_mode: str | None = Field(default=None, pattern="^(current_meal|all_meals)$")
    system_enable_date: str | None = Field(default=None, max_length=20)
    meal_time_windows: dict[str, list[str]] | None = None

    @field_validator("system_enable_date")
    @classmethod
    def validate_system_enable_date(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if cleaned == "":
            return ""
        date.fromisoformat(cleaned)
        return cleaned


class ChangePasswordRequest(BaseModel):
    """Change the currently logged-in admin's password."""

    old_password: str = Field(..., min_length=1, max_length=100)
    new_password: str = Field(..., min_length=6, max_length=100)


class CreateAdminAccountRequest(BaseModel):
    """Create a new admin user in ext_config."""

    username: str = Field(..., min_length=2, max_length=40, pattern="^[A-Za-z0-9_.-]+$")
    display_name: str = Field(..., min_length=1, max_length=40)
    password: str = Field(..., min_length=6, max_length=100)
    role: str = Field(default="admin", pattern="^(admin|superadmin)$")


def serialize_value(val: Any) -> Any:
    """Helper to normalize date/datetime values in dict outputs."""
    return val
