"""Business logic for big-screen projection, admin records, room clearing, and config."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from typing import Any

from fastapi import HTTPException, status

from backend.auth import hash_password, verify_password
from backend.config import APP_DB_TYPE, SOURCE_TABLE_NAME
from backend.db import db_cursor, get_source_now, source_db_cursor
from backend.parser import (
    normalize_room_name,
    parse_room_sort_key,
    parse_suggest_rules,
    rule_matches_date,
)
from backend.schemas import ConfigUpdateRequest, RuleInput

WEEKDAY_NAMES = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def _fmt_dt(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(val, date):
        return val.strftime("%Y-%m-%d")
    return str(val)


def _fmt_date(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date().isoformat()
    if isinstance(val, date):
        return val.isoformat()
    return str(val)[:10]


def _parse_dt(val: Any) -> datetime | None:
    """Parse datetime or ISO/SQL timestamp string into naive datetime."""
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.replace(tzinfo=None)
    if isinstance(val, date):
        return datetime(val.year, val.month, val.day)
    text = str(val).strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "")).replace(tzinfo=None)
    except ValueError:
        return None


def _load_all_config() -> dict[str, str]:
    with db_cursor() as cursor:
        cursor.execute("SELECT `config_key`, `config_value` FROM `ext_config`")
        return {row["config_key"]: row["config_value"] for row in cursor.fetchall()}


def get_session_secret() -> str:
    cfg = _load_all_config()
    return cfg.get("session_secret", "fallback-dev-secret")


def get_admin_accounts() -> list[dict[str, Any]]:
    cfg = _load_all_config()
    raw = cfg.get("admin_accounts", "[]")
    try:
        data = json.loads(raw)
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


def _save_config_entry(cursor: Any, key: str, value: str) -> None:
    now_dt = datetime.now().replace(microsecond=0)
    if APP_DB_TYPE == "sqlite":
        cursor.execute(
            """
            INSERT INTO `ext_config` (`config_key`, `config_value`, `modify_time`)
            VALUES (%s, %s, %s)
            ON CONFLICT(`config_key`) DO UPDATE SET
              `config_value` = excluded.`config_value`,
              `modify_time` = excluded.`modify_time`
            """,
            (key, value, now_dt),
        )
    else:
        cursor.execute(
            """
            INSERT INTO `ext_config` (`config_key`, `config_value`, `modify_time`)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE
              `config_value` = VALUES(`config_value`),
              `modify_time` = VALUES(`modify_time`)
            """,
            (key, value, now_dt),
        )


def _resolve_enable_date(cfg: dict[str, str]) -> tuple[date, str, str, str]:
    """Resolve effective legacy-cutoff date, raw override, default date, and deploy date."""
    deployed_raw = (cfg.get("system_deployed_date") or "").strip()
    try:
        deployed_dt = date.fromisoformat(deployed_raw[:10]) if deployed_raw else date.today()
    except ValueError:
        deployed_dt = date.today()

    default_enable = deployed_dt - timedelta(days=7)
    enable_raw = (cfg.get("system_enable_date") or "").strip()
    if enable_raw:
        try:
            effective = date.fromisoformat(enable_raw[:10])
        except ValueError:
            effective = default_enable
            enable_raw = ""
    else:
        effective = default_enable

    return effective, enable_raw, default_enable.isoformat(), deployed_dt.isoformat()


def get_public_config() -> dict[str, Any]:
    """Return non-sensitive config values used by both the big screen and admin UI."""
    cfg = _load_all_config()
    try:
        windows = json.loads(cfg.get("meal_time_windows", "{}"))
    except json.JSONDecodeError:
        windows = {
            "breakfast": ["06:00", "09:30"],
            "lunch": ["10:00", "14:00"],
            "dinner": ["14:00", "21:00"],
        }
    enable_dt, enable_raw, default_enable_iso, deployed_iso = _resolve_enable_date(cfg)
    return {
        "screen_title": cfg.get("screen_title", "特殊用餐信息展示大屏"),
        "meal_time_windows": windows,
        "refresh_interval_sec": int(cfg.get("refresh_interval_sec", "30") or 30),
        "default_admin_days": int(cfg.get("default_admin_days", "7") or 7),
        "show_unconfigured_on_screen": cfg.get("show_unconfigured_on_screen", "true").lower()
        == "true",
        "screen_theme": cfg.get("screen_theme", "dark"),
        "screen_font_scale": float(cfg.get("screen_font_scale", "1.0") or 1.0),
        "screen_display_mode": cfg.get("screen_display_mode", "current_meal"),
        "system_enable_date": enable_dt.isoformat(),
        "system_enable_date_raw": enable_raw,
        "system_default_enable_date": default_enable_iso,
        "system_deployed_date": deployed_iso,
    }


def _load_cleared_rooms_map(cursor: Any) -> dict[str, dict[str, Any]]:
    cursor.execute(
        "SELECT `room_name`, `cleared_at`, `cleared_by`, `remark`, `modify_time` FROM `ext_room_status`"
    )
    result: dict[str, dict[str, Any]] = {}
    for row in cursor.fetchall():
        norm = normalize_room_name(row["room_name"])
        if norm:
            result[norm] = row
    return result


def _is_record_cleared(record: dict[str, Any], cleared_map: dict[str, dict[str, Any]]) -> bool:
    norm = normalize_room_name(record.get("room_name"))
    cleared = cleared_map.get(norm)
    if not cleared:
        return False
    rec_time = _parse_dt(record.get("create_time"))
    cleared_time = _parse_dt(cleared.get("cleared_at"))
    if rec_time is not None and cleared_time is not None:
        return rec_time <= cleared_time
    return True


def _serialize_rule(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "record_id": int(row["record_id"]) if row.get("record_id") is not None else None,
        "room_name": normalize_room_name(row["room_name"]),
        "eat_brief": row["eat_brief"],
        "meal_breakfast": bool(row["meal_breakfast"]),
        "meal_lunch": bool(row["meal_lunch"]),
        "meal_dinner": bool(row["meal_dinner"]),
        "is_recurring": bool(row["is_recurring"]),
        "recur_weekdays": row.get("recur_weekdays"),
        "start_date": _fmt_date(row["start_date"]),
        "end_date": _fmt_date(row.get("end_date")),
        "is_enabled": bool(row["is_enabled"]),
        "updated_by": row.get("updated_by"),
        "create_time": _fmt_dt(row.get("create_time")),
        "modify_time": _fmt_dt(row.get("modify_time")),
    }


def get_screen_data(target_date: date) -> dict[str, Any]:
    """Compute the big-screen display payload for `target_date`."""
    public_cfg = get_public_config()
    show_unconfigured = public_cfg["show_unconfigured_on_screen"]
    cutoff_dt = datetime.combine(
        date.fromisoformat(public_cfg["system_enable_date"]), time.min
    )

    with db_cursor() as cursor:
        cleared_map = _load_cleared_rooms_map(cursor)

        cursor.execute("SELECT * FROM `ext_info` ORDER BY `id` ASC")
        ext_rows = cursor.fetchall()

    with source_db_cursor() as src_cursor:
        src_cursor.execute(
            f"""
            SELECT `id`, `ban_an_id`, `suggest`, `room_name`, `create_user_fullname`,
                   `dept_name`, `apply_date`, `status`, `execute_report`, `remarks`,
                   `create_time`, `modify_time`
            FROM `{SOURCE_TABLE_NAME}`
            WHERE `type` = 1 AND `delete_state` = 0 AND `status` = 2
              AND (`create_time` >= %s OR `apply_date` >= %s)
            ORDER BY `id` DESC
            """,
            (cutoff_dt, cutoff_dt),
        )
        received_records = src_cursor.fetchall()

    configured_record_ids = {
        int(row["record_id"]) for row in ext_rows if row.get("record_id") is not None
    }

    # Group meal items by meal -> normalized room_name -> items list
    meal_buckets: dict[str, dict[str, list[dict[str, Any]]]] = {
        "breakfast": defaultdict(list),
        "lunch": defaultdict(list),
        "dinner": defaultdict(list),
    }

    # 1. Add active configured rules matching target_date
    for row in ext_rows:
        if not rule_matches_date(row, target_date):
            continue
        room = normalize_room_name(row.get("room_name"))
        if not room:
            continue
        item = {
            "id": int(row["id"]),
            "record_id": int(row["record_id"]) if row.get("record_id") is not None else None,
            "eat_brief": row["eat_brief"],
            "is_recurring": bool(row["is_recurring"]),
            "recur_weekdays": row.get("recur_weekdays"),
            "start_date": _fmt_date(row["start_date"]),
            "end_date": _fmt_date(row.get("end_date")),
            "source": "manual" if row.get("record_id") is None else "configured",
        }
        if int(row.get("meal_breakfast", 0)) == 1:
            meal_buckets["breakfast"][room].append(item)
        if int(row.get("meal_lunch", 0)) == 1:
            meal_buckets["lunch"][room].append(item)
        if int(row.get("meal_dinner", 0)) == 1:
            meal_buckets["dinner"][room].append(item)

    # 2. Check unconfigured records with status = 2 (已执行 / 已接收)
    unconfigured_count = 0
    for rec in received_records:
        rec_id = int(rec["id"])
        if rec_id in configured_record_ids:
            continue
        if _is_record_cleared(rec, cleared_map):
            continue

        unconfigured_count += 1
        if not show_unconfigured:
            continue

        room = normalize_room_name(rec.get("room_name"))
        if not room:
            continue

        base_dt = rec.get("apply_date") or rec.get("create_time")
        drafts = parse_suggest_rules(rec.get("suggest"), base_dt)
        for idx, draft in enumerate(drafts):
            draft_check = {**draft, "is_enabled": 1}
            if not rule_matches_date(draft_check, target_date):
                continue
            item = {
                "id": -(rec_id * 100 + idx + 1),
                "record_id": rec_id,
                "eat_brief": draft["eat_brief"],
                "is_recurring": bool(draft["is_recurring"]),
                "recur_weekdays": draft.get("recur_weekdays"),
                "start_date": _fmt_date(draft["start_date"]),
                "end_date": _fmt_date(draft.get("end_date")),
                "source": "unconfigured",
            }
            if draft["meal_breakfast"] == 1:
                meal_buckets["breakfast"][room].append(item)
            if draft["meal_lunch"] == 1:
                meal_buckets["lunch"][room].append(item)
            if draft["meal_dinner"] == 1:
                meal_buckets["dinner"][room].append(item)

    meals_output: dict[str, list[dict[str, Any]]] = {}
    unique_rooms: set[str] = set()
    total_items = 0

    for meal_key in ("breakfast", "lunch", "dinner"):
        rooms_map = meal_buckets[meal_key]
        sorted_rooms = sorted(rooms_map.keys(), key=parse_room_sort_key)
        meal_list = []
        for room in sorted_rooms:
            items = rooms_map[room]
            if not items:
                continue
            unique_rooms.add(room)
            total_items += len(items)
            meal_list.append({"room_name": room, "items": items})
        meals_output[meal_key] = meal_list

    today = date.today()
    return {
        "date": target_date.isoformat(),
        "weekday_label": WEEKDAY_NAMES[target_date.weekday()],
        "is_today": target_date == today,
        "server_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "config": public_cfg,
        "stats": {
            "total_rooms": len(unique_rooms),
            "total_items": total_items,
            "breakfast_rooms": len(meals_output["breakfast"]),
            "lunch_rooms": len(meals_output["lunch"]),
            "dinner_rooms": len(meals_output["dinner"]),
            "unconfigured_count": unconfigured_count,
        },
        "meals": meals_output,
    }


def list_admin_records(
    days: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    room: str | None = None,
    status_filter: str = "all",
    config_state: str = "all",
    recurring: str = "all",
    include_cleared: bool = False,
) -> dict[str, Any]:
    """List special dining records from original table with their ext_info rules and summaries."""
    public_cfg = get_public_config()
    effective_days = public_cfg["default_admin_days"] if days is None else days
    enable_date_iso = public_cfg["system_enable_date"]
    cutoff_dt = datetime.combine(date.fromisoformat(enable_date_iso), time.min)

    if start_date is None and end_date is None and effective_days > 0:
        end_date = date.today()
        start_date = end_date - timedelta(days=effective_days - 1)

    with db_cursor() as cursor:
        cleared_map = _load_cleared_rooms_map(cursor)
        cursor.execute("SELECT * FROM `ext_info` ORDER BY `id` ASC")
        ext_rows = cursor.fetchall()

    with source_db_cursor() as src_cursor:
        src_cursor.execute(
            f"""
            SELECT `id`, `ban_an_id`, `suggest`, `room_name`, `create_user_fullname`,
                   `dept_name`, `apply_date`, `approver`, `approved_time`, `commit_time`,
                   `status`, `execute_report`, `remarks`, `create_time`, `modify_time`
            FROM `{SOURCE_TABLE_NAME}`
            WHERE `type` = 1 AND `delete_state` = 0
              AND (`create_time` >= %s OR `apply_date` >= %s)
            ORDER BY `create_time` DESC, `id` DESC
            """,
            (cutoff_dt, cutoff_dt),
        )
        all_records = src_cursor.fetchall()

    rules_by_record: dict[int, list[dict[str, Any]]] = defaultdict(list)
    manual_rules: list[dict[str, Any]] = []
    active_recurring_count = 0

    for row in ext_rows:
        serialized = _serialize_rule(row)
        if serialized["is_enabled"] and serialized["is_recurring"]:
            active_recurring_count += 1
        if serialized["record_id"] is None:
            manual_rules.append(serialized)
        else:
            rules_by_record[serialized["record_id"]].append(serialized)

    manual_rules.sort(key=lambda r: (parse_room_sort_key(r["room_name"]), -r["id"]))

    unconfigured_status2_total = 0
    for rec in all_records:
        rec_id = int(rec["id"])
        if (
            int(rec.get("status") or 0) == 2
            and rec_id not in rules_by_record
            and not _is_record_cleared(rec, cleared_map)
        ):
            unconfigured_status2_total += 1

    room_query = normalize_room_name(room) if room else ""
    filtered_items: list[dict[str, Any]] = []
    status_2_count = 0
    status_1_count = 0

    for rec in all_records:
        rec_id = int(rec["id"])
        rec_room = normalize_room_name(rec.get("room_name"))
        rec_rules = rules_by_record.get(rec_id, [])
        is_configured = len(rec_rules) > 0
        is_cleared = _is_record_cleared(rec, cleared_map)

        # Date filter: match either create_time or apply_date inside [start_date, end_date]
        if start_date or end_date:
            c_dt = rec["create_time"].date() if isinstance(rec.get("create_time"), datetime) else None
            a_dt = rec["apply_date"].date() if isinstance(rec.get("apply_date"), datetime) else None

            def _in_range(d: date | None) -> bool:
                if d is None:
                    return False
                if start_date and d < start_date:
                    return False
                if end_date and d > end_date:
                    return False
                return True

            if not (_in_range(c_dt) or _in_range(a_dt)):
                continue

        if not include_cleared and is_cleared and not any(r["is_enabled"] for r in rec_rules):
            continue

        if room_query and room_query not in rec_room:
            continue

        rec_status = int(rec.get("status") or 0)
        if status_filter in ("1", "2") and rec_status != int(status_filter):
            continue

        if config_state == "configured" and not is_configured:
            continue
        if config_state == "unconfigured" and is_configured:
            continue

        if is_configured:
            has_recurring = any(r["is_recurring"] for r in rec_rules)
        else:
            base_dt = rec.get("apply_date") or rec.get("create_time")
            drafts = parse_suggest_rules(rec.get("suggest"), base_dt)
            has_recurring = any(int(d.get("is_recurring", 0)) == 1 for d in drafts)

        if recurring == "recurring" and not has_recurring:
            continue

        if rec_status == 2:
            status_2_count += 1
        elif rec_status == 1:
            status_1_count += 1

        filtered_items.append(
            {
                "id": rec_id,
                "ban_an_id": rec.get("ban_an_id"),
                "room_name": rec_room,
                "suggest": rec.get("suggest") or "",
                "create_user_fullname": rec.get("create_user_fullname"),
                "dept_name": rec.get("dept_name"),
                "apply_date": _fmt_dt(rec.get("apply_date")),
                "approver": rec.get("approver"),
                "approved_time": _fmt_dt(rec.get("approved_time")),
                "commit_time": _fmt_dt(rec.get("commit_time")),
                "status": rec_status,
                "execute_report": rec.get("execute_report"),
                "remarks": rec.get("remarks"),
                "create_time": _fmt_dt(rec.get("create_time")),
                "is_configured": is_configured,
                "has_recurring": has_recurring,
                "is_cleared": is_cleared,
                "rules": rec_rules,
            }
        )

    filtered_manual_rules = (
        [r for r in manual_rules if r["is_recurring"]]
        if recurring == "recurring"
        else manual_rules
    )

    return {
        "filters": {
            "days": effective_days,
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
            "system_enable_date": enable_date_iso,
        },
        "summary": {
            "total_in_range": len(filtered_items),
            "status_2_count": status_2_count,
            "status_1_count": status_1_count,
            "unconfigured_status2_count": unconfigured_status2_total,
            "active_recurring_count": active_recurring_count,
            "total_all_records": len(all_records),
        },
        "records": filtered_items,
        "manual_rules": filtered_manual_rules,
    }


def preview_parse_record(record_id: int) -> dict[str, Any]:
    """Run offline parser on an original record's `suggest` to generate rule drafts."""
    with source_db_cursor() as src_cursor:
        src_cursor.execute(
            f"""
            SELECT `id`, `room_name`, `suggest`, `apply_date`, `create_time`, `status`
            FROM `{SOURCE_TABLE_NAME}`
            WHERE `id` = %s AND `type` = 1 AND `delete_state` = 0
            """,
            (record_id,),
        )
        rec = src_cursor.fetchone()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="原记录不存在")

    room = normalize_room_name(rec.get("room_name"))
    base_dt = rec.get("apply_date") or rec.get("create_time")
    drafts = parse_suggest_rules(rec.get("suggest"), base_dt)
    return {
        "record_id": record_id,
        "room_name": room,
        "drafts": [
            {
                "id": None,
                "room_name": room,
                "eat_brief": d["eat_brief"],
                "meal_breakfast": bool(d["meal_breakfast"]),
                "meal_lunch": bool(d["meal_lunch"]),
                "meal_dinner": bool(d["meal_dinner"]),
                "is_recurring": bool(d["is_recurring"]),
                "recur_weekdays": d.get("recur_weekdays"),
                "start_date": d["start_date"].isoformat(),
                "end_date": d["end_date"].isoformat() if d.get("end_date") else None,
                "is_enabled": True,
            }
            for d in drafts
        ],
    }


def _validate_rule_meals_and_dates(rule: RuleInput) -> None:
    if not (rule.meal_breakfast or rule.meal_lunch or rule.meal_dinner):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请至少勾选一个餐次（早餐/午餐/晚餐）",
        )
    if rule.end_date is not None and rule.end_date < rule.start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="结束日期不能早于开始日期",
        )


def save_record_rules(
    record_id: int, rules: list[RuleInput], admin_username: str
) -> list[dict[str, Any]]:
    """Atomically save 1..N ext_info rules linked to a single original record."""
    for rule in rules:
        _validate_rule_meals_and_dates(rule)

    with source_db_cursor() as src_cursor:
        src_cursor.execute(
            f"SELECT `id` FROM `{SOURCE_TABLE_NAME}` WHERE `id` = %s AND `type` = 1 AND `delete_state` = 0",
            (record_id,),
        )
        if not src_cursor.fetchone():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="原记录不存在")

    with db_cursor(commit=True) as cursor:
        cursor.execute("SELECT `id` FROM `ext_info` WHERE `record_id` = %s", (record_id,))
        existing_ids = {int(r["id"]) for r in cursor.fetchall()}

        kept_ids: set[int] = set()
        for rule in rules:
            room_norm = normalize_room_name(rule.room_name)
            end_val = None if (rule.is_recurring and rule.end_date is None) else rule.end_date
            if rule.id is not None and rule.id in existing_ids:
                kept_ids.add(rule.id)
                cursor.execute(
                    """
                    UPDATE `ext_info`
                    SET `room_name` = %s,
                        `eat_brief` = %s,
                        `meal_breakfast` = %s,
                        `meal_lunch` = %s,
                        `meal_dinner` = %s,
                        `is_recurring` = %s,
                        `recur_weekdays` = %s,
                        `start_date` = %s,
                        `end_date` = %s,
                        `is_enabled` = %s,
                        `updated_by` = %s,
                        `modify_time` = %s
                    WHERE `id` = %s AND `record_id` = %s
                    """,
                    (
                        room_norm,
                        rule.eat_brief,
                        int(rule.meal_breakfast),
                        int(rule.meal_lunch),
                        int(rule.meal_dinner),
                        int(rule.is_recurring),
                        rule.recur_weekdays,
                        rule.start_date,
                        end_val,
                        int(rule.is_enabled),
                        admin_username,
                        datetime.now().replace(microsecond=0),
                        rule.id,
                        record_id,
                    ),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO `ext_info` (
                      `record_id`, `room_name`, `eat_brief`,
                      `meal_breakfast`, `meal_lunch`, `meal_dinner`,
                      `is_recurring`, `recur_weekdays`, `start_date`, `end_date`,
                      `is_enabled`, `updated_by`
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        record_id,
                        room_norm,
                        rule.eat_brief,
                        int(rule.meal_breakfast),
                        int(rule.meal_lunch),
                        int(rule.meal_dinner),
                        int(rule.is_recurring),
                        rule.recur_weekdays,
                        rule.start_date,
                        end_val,
                        int(rule.is_enabled),
                        admin_username,
                    ),
                )
                kept_ids.add(int(cursor.lastrowid))

        to_delete = existing_ids - kept_ids
        if to_delete:
            placeholders = ",".join(["%s"] * len(to_delete))
            cursor.execute(
                f"DELETE FROM `ext_info` WHERE `record_id` = %s AND `id` IN ({placeholders})",
                (record_id, *to_delete),
            )

        cursor.execute(
            "SELECT * FROM `ext_info` WHERE `record_id` = %s ORDER BY `id` ASC", (record_id,)
        )
        return [_serialize_rule(r) for r in cursor.fetchall()]


def create_manual_rule(rule: RuleInput, admin_username: str) -> dict[str, Any]:
    """Create a standalone rule in ext_info not bound to an original record."""
    _validate_rule_meals_and_dates(rule)
    room_norm = normalize_room_name(rule.room_name)
    end_val = None if (rule.is_recurring and rule.end_date is None) else rule.end_date

    with db_cursor(commit=True) as cursor:
        cursor.execute(
            """
            INSERT INTO `ext_info` (
              `record_id`, `room_name`, `eat_brief`,
              `meal_breakfast`, `meal_lunch`, `meal_dinner`,
              `is_recurring`, `recur_weekdays`, `start_date`, `end_date`,
              `is_enabled`, `updated_by`
            ) VALUES (NULL, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                room_norm,
                rule.eat_brief,
                int(rule.meal_breakfast),
                int(rule.meal_lunch),
                int(rule.meal_dinner),
                int(rule.is_recurring),
                rule.recur_weekdays,
                rule.start_date,
                end_val,
                int(rule.is_enabled),
                admin_username,
            ),
        )
        new_id = int(cursor.lastrowid)
        cursor.execute("SELECT * FROM `ext_info` WHERE `id` = %s", (new_id,))
        return _serialize_rule(cursor.fetchone())


def update_rule(rule_id: int, rule: RuleInput, admin_username: str) -> dict[str, Any]:
    """Update a single ext_info rule by its ID."""
    _validate_rule_meals_and_dates(rule)
    room_norm = normalize_room_name(rule.room_name)
    end_val = None if (rule.is_recurring and rule.end_date is None) else rule.end_date

    with db_cursor(commit=True) as cursor:
        cursor.execute("SELECT `id` FROM `ext_info` WHERE `id` = %s", (rule_id,))
        if not cursor.fetchone():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="规则不存在")

        cursor.execute(
            """
            UPDATE `ext_info`
            SET `room_name` = %s,
                `eat_brief` = %s,
                `meal_breakfast` = %s,
                `meal_lunch` = %s,
                `meal_dinner` = %s,
                `is_recurring` = %s,
                `recur_weekdays` = %s,
                `start_date` = %s,
                `end_date` = %s,
                `is_enabled` = %s,
                `updated_by` = %s,
                `modify_time` = %s
            WHERE `id` = %s
            """,
            (
                room_norm,
                rule.eat_brief,
                int(rule.meal_breakfast),
                int(rule.meal_lunch),
                int(rule.meal_dinner),
                int(rule.is_recurring),
                rule.recur_weekdays,
                rule.start_date,
                end_val,
                int(rule.is_enabled),
                admin_username,
                datetime.now().replace(microsecond=0),
                rule_id,
            ),
        )
        cursor.execute("SELECT * FROM `ext_info` WHERE `id` = %s", (rule_id,))
        return _serialize_rule(cursor.fetchone())


def delete_rule(rule_id: int) -> None:
    """Delete an ext_info rule by ID."""
    with db_cursor(commit=True) as cursor:
        cursor.execute("DELETE FROM `ext_info` WHERE `id` = %s", (rule_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="规则不存在")


def list_rooms() -> dict[str, Any]:
    """List active rooms (with enabled rules or unconfigured status=2 records) and cleared rooms."""
    public_cfg = get_public_config()
    cutoff_dt = datetime.combine(
        date.fromisoformat(public_cfg["system_enable_date"]), time.min
    )

    with db_cursor() as cursor:
        cleared_map = _load_cleared_rooms_map(cursor)
        cursor.execute("SELECT * FROM `ext_info` ORDER BY `id` ASC")
        ext_rows = cursor.fetchall()

    with source_db_cursor() as src_cursor:
        src_cursor.execute(
            f"""
            SELECT `id`, `room_name`, `suggest`, `apply_date`, `create_time`, `status`
            FROM `{SOURCE_TABLE_NAME}`
            WHERE `type` = 1 AND `delete_state` = 0 AND `status` = 2
              AND (`create_time` >= %s OR `apply_date` >= %s)
            ORDER BY `id` DESC
            """,
            (cutoff_dt, cutoff_dt),
        )
        received_records = src_cursor.fetchall()

    configured_ids = {int(r["record_id"]) for r in ext_rows if r.get("record_id") is not None}
    active_by_room: dict[str, dict[str, Any]] = {}

    def _ensure_room(room: str) -> dict[str, Any]:
        if room not in active_by_room:
            active_by_room[room] = {
                "room_name": room,
                "rules": [],
                "unconfigured_records": [],
                "recurring_count": 0,
            }
        return active_by_room[room]

    for row in ext_rows:
        if int(row.get("is_enabled", 0)) != 1:
            continue
        room = normalize_room_name(row.get("room_name"))
        if not room:
            continue
        entry = _ensure_room(room)
        serialized = _serialize_rule(row)
        entry["rules"].append(serialized)
        if serialized["is_recurring"]:
            entry["recurring_count"] += 1

    for rec in received_records:
        rec_id = int(rec["id"])
        if rec_id in configured_ids or _is_record_cleared(rec, cleared_map):
            continue
        room = normalize_room_name(rec.get("room_name"))
        if not room:
            continue
        entry = _ensure_room(room)
        entry["unconfigured_records"].append(
            {
                "id": rec_id,
                "suggest": rec.get("suggest") or "",
                "apply_date": _fmt_dt(rec.get("apply_date")),
                "create_time": _fmt_dt(rec.get("create_time")),
            }
        )

    active_rooms = sorted(active_by_room.values(), key=lambda x: parse_room_sort_key(x["room_name"]))
    cleared_rooms = sorted(
        [
            {
                "room_name": norm,
                "cleared_at": _fmt_dt(row["cleared_at"]),
                "cleared_by": row.get("cleared_by"),
                "remark": row.get("remark"),
            }
            for norm, row in cleared_map.items()
        ],
        key=lambda x: parse_room_sort_key(x["room_name"]),
    )

    return {"active_rooms": active_rooms, "cleared_rooms": cleared_rooms}


def clear_room(room_name: str, remark: str | None, admin_username: str) -> dict[str, Any]:
    """Clear a room: disable all enabled ext_info rules for the room and record cleared_at."""
    room_norm = normalize_room_name(room_name)
    if not room_norm:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="房间号无效")

    now_dt = get_source_now()
    local_now = datetime.now().replace(microsecond=0)
    with db_cursor(commit=True) as cursor:
        cursor.execute(
            """
            UPDATE `ext_info`
            SET `is_enabled` = 0, `updated_by` = %s, `modify_time` = %s
            WHERE UPPER(TRIM(`room_name`)) = %s AND `is_enabled` = 1
            """,
            (admin_username, local_now, room_norm),
        )
        disabled_count = cursor.rowcount

        remark_val = (remark or "").strip() or "人员已离开"
        if APP_DB_TYPE == "sqlite":
            cursor.execute(
                """
                INSERT INTO `ext_room_status` (`room_name`, `cleared_at`, `cleared_by`, `remark`, `modify_time`)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT(`room_name`) DO UPDATE SET
                  `cleared_at` = excluded.`cleared_at`,
                  `cleared_by` = excluded.`cleared_by`,
                  `remark` = excluded.`remark`,
                  `modify_time` = excluded.`modify_time`
                """,
                (room_norm, now_dt, admin_username, remark_val, local_now),
            )
        else:
            cursor.execute(
                """
                INSERT INTO `ext_room_status` (`room_name`, `cleared_at`, `cleared_by`, `remark`, `modify_time`)
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                  `cleared_at` = VALUES(`cleared_at`),
                  `cleared_by` = VALUES(`cleared_by`),
                  `remark` = VALUES(`remark`),
                  `modify_time` = VALUES(`modify_time`)
                """,
                (room_norm, now_dt, admin_username, remark_val, local_now),
            )

    return {
        "room_name": room_norm,
        "disabled_rules_count": disabled_count,
        "cleared_at": _fmt_dt(now_dt),
    }


def restore_room(
    room_name: str, re_enable_rules: bool, admin_username: str
) -> dict[str, Any]:
    """Undo room clearing and optionally re-enable non-expired rules for the room."""
    room_norm = normalize_room_name(room_name)
    with db_cursor(commit=True) as cursor:
        cursor.execute(
            "DELETE FROM `ext_room_status` WHERE UPPER(TRIM(`room_name`)) = %s",
            (room_norm,),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到该房间的清退记录")

        re_enabled_count = 0
        if re_enable_rules:
            cursor.execute(
                """
                UPDATE `ext_info`
                SET `is_enabled` = 1, `updated_by` = %s, `modify_time` = %s
                WHERE UPPER(TRIM(`room_name`)) = %s
                  AND `is_enabled` = 0
                  AND (`end_date` IS NULL OR `end_date` >= %s)
                """,
                (admin_username, datetime.now().replace(microsecond=0), room_norm, date.today()),
            )
            re_enabled_count = cursor.rowcount

    return {"room_name": room_norm, "re_enabled_rules_count": re_enabled_count}


def update_system_config(payload: ConfigUpdateRequest) -> dict[str, Any]:
    """Persist editable display/admin config entries in ext_config."""
    with db_cursor(commit=True) as cursor:
        if payload.screen_title is not None:
            _save_config_entry(cursor, "screen_title", payload.screen_title.strip())
        if payload.refresh_interval_sec is not None:
            _save_config_entry(cursor, "refresh_interval_sec", str(payload.refresh_interval_sec))
        if payload.default_admin_days is not None:
            _save_config_entry(cursor, "default_admin_days", str(payload.default_admin_days))
        if payload.show_unconfigured_on_screen is not None:
            _save_config_entry(
                cursor,
                "show_unconfigured_on_screen",
                "true" if payload.show_unconfigured_on_screen else "false",
            )
        if payload.screen_theme is not None:
            _save_config_entry(cursor, "screen_theme", payload.screen_theme)
        if payload.screen_font_scale is not None:
            _save_config_entry(cursor, "screen_font_scale", str(payload.screen_font_scale))
        if payload.screen_display_mode is not None:
            _save_config_entry(cursor, "screen_display_mode", payload.screen_display_mode)
        if payload.system_enable_date is not None:
            _save_config_entry(cursor, "system_enable_date", payload.system_enable_date)
        if payload.meal_time_windows is not None:
            _save_config_entry(
                cursor,
                "meal_time_windows",
                json.dumps(payload.meal_time_windows, ensure_ascii=False),
            )

    return get_public_config()


def authenticate_admin(username: str, password: str) -> dict[str, Any]:
    """Verify username/password against ext_config.admin_accounts."""
    accounts = get_admin_accounts()
    matched = next((acc for acc in accounts if acc.get("username") == username.strip()), None)
    if not matched or not verify_password(password, matched.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )
    return {
        "username": matched["username"],
        "display_name": matched.get("display_name") or matched["username"],
        "role": matched.get("role", "admin"),
        "is_default_password": bool(matched.get("is_default_password", False)),
    }


def list_safe_admin_accounts() -> list[dict[str, Any]]:
    """Return admin accounts without exposing password hashes."""
    return [
        {
            "username": acc["username"],
            "display_name": acc.get("display_name") or acc["username"],
            "role": acc.get("role", "admin"),
            "is_default_password": bool(acc.get("is_default_password", False)),
        }
        for acc in get_admin_accounts()
    ]


def change_admin_password(username: str, old_password: str, new_password: str) -> None:
    """Update an admin user's password after verifying the old password."""
    accounts = get_admin_accounts()
    idx = next((i for i, acc in enumerate(accounts) if acc.get("username") == username), None)
    if idx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="账号不存在")

    if not verify_password(old_password, accounts[idx].get("password_hash", "")):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="原密码不正确")

    accounts[idx]["password_hash"] = hash_password(new_password)
    accounts[idx]["is_default_password"] = False

    with db_cursor(commit=True) as cursor:
        _save_config_entry(cursor, "admin_accounts", json.dumps(accounts, ensure_ascii=False))


def create_admin_account(
    username: str, display_name: str, password: str, role: str
) -> list[dict[str, Any]]:
    """Add a new admin account to ext_config.admin_accounts."""
    accounts = get_admin_accounts()
    if any(acc.get("username") == username for acc in accounts):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该用户名已存在")

    accounts.append(
        {
            "username": username,
            "display_name": display_name.strip(),
            "password_hash": hash_password(password),
            "role": role,
            "is_default_password": False,
        }
    )
    with db_cursor(commit=True) as cursor:
        _save_config_entry(cursor, "admin_accounts", json.dumps(accounts, ensure_ascii=False))
    return list_safe_admin_accounts()


def delete_admin_account(target_username: str, current_username: str) -> list[dict[str, Any]]:
    """Delete an admin account (blocking self-deletion or deleting the last admin)."""
    if target_username == current_username:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不能删除当前登录账号")

    accounts = get_admin_accounts()
    remaining = [acc for acc in accounts if acc.get("username") != target_username]
    if len(remaining) == len(accounts):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="账号不存在")
    if not remaining:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="至少保留一个管理员账号")

    with db_cursor(commit=True) as cursor:
        _save_config_entry(cursor, "admin_accounts", json.dumps(remaining, ensure_ascii=False))
    return list_safe_admin_accounts()
