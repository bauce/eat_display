"""Admin authentication, records management, room clearing, and system settings APIs."""

from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query, Response

from backend import services
from backend.auth import (
    SESSION_COOKIE_NAME,
    SESSION_TTL_SECONDS,
    create_session_token,
    require_admin_from_cookie,
)
from backend.schemas import (
    ChangePasswordRequest,
    ClearRoomRequest,
    ConfigUpdateRequest,
    CreateAdminAccountRequest,
    LoginRequest,
    RestoreRoomRequest,
    RuleInput,
    SaveRecordRulesRequest,
)

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.post("/login")
def admin_login(payload: LoginRequest, response: Response) -> dict[str, Any]:
    """Authenticate an admin user and set an HttpOnly session cookie."""
    admin = services.authenticate_admin(payload.username, payload.password)
    secret = services.get_session_secret()
    token = create_session_token(admin["username"], admin["display_name"], secret)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        path="/",
    )
    return {"user": admin}


@router.post("/logout")
def admin_logout(response: Response) -> dict[str, bool]:
    """Clear the admin session cookie."""
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/me")
def admin_me(admin: dict[str, Any] = Depends(require_admin_from_cookie)) -> dict[str, Any]:
    """Return the currently authenticated admin profile."""
    return {"user": admin}


@router.get("/records")
def list_records(
    days: int | None = Query(default=None, ge=0, le=3650),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    room: str | None = Query(default=None),
    status_filter: str = Query(default="all", alias="status"),
    config_state: str = Query(default="all"),
    recurring: str = Query(default="all"),
    include_cleared: bool = Query(default=False),
    admin: dict[str, Any] = Depends(require_admin_from_cookie),
) -> dict[str, Any]:
    """List special dining applications and their configured ext_info rules."""
    return services.list_admin_records(
        days=days,
        start_date=start_date,
        end_date=end_date,
        room=room,
        status_filter=status_filter,
        config_state=config_state,
        recurring=recurring,
        include_cleared=include_cleared,
    )


@router.post("/records/{record_id}/parse-preview")
def parse_preview(
    record_id: int,
    admin: dict[str, Any] = Depends(require_admin_from_cookie),
) -> dict[str, Any]:
    """Generate rule drafts from a record's suggest text using the offline parser."""
    return services.preview_parse_record(record_id)


@router.put("/records/{record_id}/rules")
def save_record_rules(
    record_id: int,
    payload: SaveRecordRulesRequest,
    admin: dict[str, Any] = Depends(require_admin_from_cookie),
) -> dict[str, Any]:
    """Save 1..N ext_info rules for a given original record."""
    rules = services.save_record_rules(record_id, payload.rules, admin["username"])
    return {"rules": rules}


@router.post("/rules")
def create_manual_rule(
    payload: RuleInput,
    admin: dict[str, Any] = Depends(require_admin_from_cookie),
) -> dict[str, Any]:
    """Create a standalone special dining rule without an original record."""
    rule = services.create_manual_rule(payload, admin["username"])
    return {"rule": rule}


@router.put("/rules/{rule_id}")
def update_rule(
    rule_id: int,
    payload: RuleInput,
    admin: dict[str, Any] = Depends(require_admin_from_cookie),
) -> dict[str, Any]:
    """Update an existing ext_info rule."""
    rule = services.update_rule(rule_id, payload, admin["username"])
    return {"rule": rule}


@router.delete("/rules/{rule_id}")
def delete_rule(
    rule_id: int,
    admin: dict[str, Any] = Depends(require_admin_from_cookie),
) -> dict[str, bool]:
    """Delete an ext_info rule."""
    services.delete_rule(rule_id)
    return {"ok": True}


@router.get("/rooms")
def list_rooms(
    admin: dict[str, Any] = Depends(require_admin_from_cookie),
) -> dict[str, Any]:
    """List active and cleared rooms."""
    return services.list_rooms()


@router.post("/rooms/{room_name}/clear")
def clear_room(
    room_name: str,
    payload: ClearRoomRequest,
    admin: dict[str, Any] = Depends(require_admin_from_cookie),
) -> dict[str, Any]:
    """Clear a room when the resident leaves."""
    return services.clear_room(room_name, payload.remark, admin["username"])


@router.post("/rooms/{room_name}/restore")
def restore_room(
    room_name: str,
    payload: RestoreRoomRequest,
    admin: dict[str, Any] = Depends(require_admin_from_cookie),
) -> dict[str, Any]:
    """Undo room clearing."""
    return services.restore_room(room_name, payload.re_enable_rules, admin["username"])


@router.get("/config")
def get_admin_config(
    admin: dict[str, Any] = Depends(require_admin_from_cookie),
) -> dict[str, Any]:
    """Return system config and safe admin account list."""
    return {
        "config": services.get_public_config(),
        "accounts": services.list_safe_admin_accounts(),
    }


@router.put("/config")
def update_config(
    payload: ConfigUpdateRequest,
    admin: dict[str, Any] = Depends(require_admin_from_cookie),
) -> dict[str, Any]:
    """Update system config entries."""
    return {"config": services.update_system_config(payload)}


@router.post("/account/password")
def change_password(
    payload: ChangePasswordRequest,
    admin: dict[str, Any] = Depends(require_admin_from_cookie),
) -> dict[str, bool]:
    """Change the logged-in admin's password."""
    services.change_admin_password(admin["username"], payload.old_password, payload.new_password)
    return {"ok": True}


@router.post("/accounts")
def create_account(
    payload: CreateAdminAccountRequest,
    admin: dict[str, Any] = Depends(require_admin_from_cookie),
) -> dict[str, Any]:
    """Create a new admin account."""
    accounts = services.create_admin_account(
        payload.username, payload.display_name, payload.password, payload.role
    )
    return {"accounts": accounts}


@router.delete("/accounts/{username}")
def delete_account(
    username: str,
    admin: dict[str, Any] = Depends(require_admin_from_cookie),
) -> dict[str, Any]:
    """Remove an admin account."""
    accounts = services.delete_admin_account(username, admin["username"])
    return {"accounts": accounts}
