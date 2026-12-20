"""Unit tests for room sorting, Chinese suggest parsing, and date rule matching."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.config import validate_app_db_type, validate_table_name
from backend.db import SQLiteCursorAdapter
from backend.parser import (
    normalize_room_name,
    parse_room_sort_key,
    parse_suggest_rules,
    rule_matches_date,
)
from backend.schemas import ConfigUpdateRequest
from backend.services import _parse_dt


def test_room_sorting_abc_then_numeric():
    rooms = ["C08", "A30", "A2", "B19", "101", "A15", "A14", "A26"]
    sorted_rooms = sorted(rooms, key=parse_room_sort_key)
    assert sorted_rooms == ["A2", "A14", "A15", "A26", "A30", "B19", "C08", "101"]


def test_normalize_room_name():
    assert normalize_room_name("  c08 ") == "C08"
    assert normalize_room_name("a15") == "A15"
    assert normalize_room_name(None) == ""


def test_parse_all_real_sample_suggests():
    # id=71: C08, 每餐增加一小碗酸奶
    r71 = parse_suggest_rules("申请C08对象每餐增加一小碗酸奶。", datetime(2025, 6, 14))
    assert len(r71) == 1
    assert r71[0]["meal_breakfast"] == 1
    assert r71[0]["meal_lunch"] == 1
    assert r71[0]["meal_dinner"] == 1
    assert r71[0]["is_recurring"] == 1
    assert r71[0]["start_date"] == date(2025, 6, 14)
    assert r71[0]["end_date"] is None
    assert "酸奶" in r71[0]["eat_brief"]

    # id=68: A15, multi-line with lunch noodle + 2-day extra veg
    r68 = parse_suggest_rules(
        "请于6月13日中午给该对象煮一碗红汤杂酱面，要韭菜叶面，再加一个煎蛋。\n"
        "该对象申请6月13、14日，每餐多增加一点蔬菜。",
        datetime(2025, 6, 12),
    )
    assert len(r68) == 2
    assert r68[0]["meal_breakfast"] == 0
    assert r68[0]["meal_lunch"] == 1
    assert r68[0]["meal_dinner"] == 0
    assert r68[0]["is_recurring"] == 0
    assert r68[0]["start_date"] == date(2025, 6, 13)
    assert r68[0]["end_date"] == date(2025, 6, 13)
    assert "红汤杂酱面" in r68[0]["eat_brief"]

    assert r68[1]["meal_breakfast"] == 1
    assert r68[1]["meal_lunch"] == 1
    assert r68[1]["meal_dinner"] == 1
    assert r68[1]["is_recurring"] == 0
    assert r68[1]["start_date"] == date(2025, 6, 13)
    assert r68[1]["end_date"] == date(2025, 6, 14)
    assert "蔬菜" in r68[1]["eat_brief"]

    # id=63: B19, 自2025年6月10日起不要放任何辣椒
    r63 = parse_suggest_rules(
        "申请自2025年6月10日起，对象饭菜内不要放任何辣椒。",
        datetime(2025, 6, 10),
    )
    assert len(r63) == 1
    assert (r63[0]["meal_breakfast"], r63[0]["meal_lunch"], r63[0]["meal_dinner"]) == (1, 1, 1)
    assert r63[0]["is_recurring"] == 1
    assert r63[0]["start_date"] == date(2025, 6, 10)
    assert r63[0]["end_date"] is None
    assert "不要放任何辣椒" in r63[0]["eat_brief"]

    # id=30: A14, 5月31日午餐增加一个咸鸭蛋、两个粽子
    r30 = parse_suggest_rules("5月31日午餐增加一个咸鸭蛋、两个粽子", datetime(2025, 5, 31))
    assert len(r30) == 1
    assert (r30[0]["meal_breakfast"], r30[0]["meal_lunch"], r30[0]["meal_dinner"]) == (0, 1, 0)
    assert r30[0]["is_recurring"] == 0
    assert r30[0]["start_date"] == date(2025, 5, 31)
    assert r30[0]["end_date"] == date(2025, 5, 31)
    assert "咸鸭蛋" in r30[0]["eat_brief"]

    # id=28: A30, 请今天（5月31日）为对象提供一份粽子。
    r28 = parse_suggest_rules("请今天（5月31日）为对象提供一份粽子。", datetime(2025, 5, 31))
    assert len(r28) == 1
    assert r28[0]["is_recurring"] == 0
    assert r28[0]["start_date"] == date(2025, 5, 31)
    assert r28[0]["end_date"] == date(2025, 5, 31)
    assert "粽子" in r28[0]["eat_brief"]

    # id=27: A26, 申请A26对象每天晚餐加一小碗酸奶。
    r27 = parse_suggest_rules("申请A26对象每天晚餐加一小碗酸奶。", datetime(2025, 5, 30))
    assert len(r27) == 1
    assert (r27[0]["meal_breakfast"], r27[0]["meal_lunch"], r27[0]["meal_dinner"]) == (0, 0, 1)
    assert r27[0]["is_recurring"] == 1
    assert r27[0]["start_date"] == date(2025, 5, 30)
    assert r27[0]["end_date"] is None
    assert "酸奶" in r27[0]["eat_brief"]

    # id=25: B19, 申请2025年5月28日中午，将对象主食换为面条（不吃辣椒，其他无要求），望予批准。
    r25 = parse_suggest_rules(
        "申请2025年5月28日中午，将对象主食换为面条（不吃辣椒，其他无要求），望予批准。",
        datetime(2025, 5, 27),
    )
    assert len(r25) == 1
    assert (r25[0]["meal_breakfast"], r25[0]["meal_lunch"], r25[0]["meal_dinner"]) == (0, 1, 0)
    assert r25[0]["is_recurring"] == 0
    assert r25[0]["start_date"] == date(2025, 5, 28)
    assert r25[0]["end_date"] == date(2025, 5, 28)
    assert "面条" in r25[0]["eat_brief"]


def test_rule_matches_date_cases():
    single = {
        "is_enabled": 1,
        "is_recurring": 0,
        "start_date": date(2026, 12, 15),
        "end_date": date(2026, 12, 15),
    }
    assert rule_matches_date(single, date(2026, 12, 15)) is True
    assert rule_matches_date(single, date(2026, 12, 16)) is False

    recurring = {
        "is_enabled": 1,
        "is_recurring": 1,
        "recur_weekdays": "1,3,5",  # Mon, Wed, Fri
        "start_date": date(2026, 12, 14),  # Monday
        "end_date": None,
    }
    assert rule_matches_date(recurring, date(2026, 12, 14)) is True   # Mon
    assert rule_matches_date(recurring, date(2026, 12, 15)) is False  # Tue
    assert rule_matches_date(recurring, date(2026, 12, 16)) is True   # Wed

    disabled = {**single, "is_enabled": 0}
    assert rule_matches_date(disabled, date(2026, 12, 15)) is False


def test_config_update_screen_display_mode_validation():
    ok1 = ConfigUpdateRequest(screen_display_mode="current_meal")
    assert ok1.screen_display_mode == "current_meal"
    ok2 = ConfigUpdateRequest(screen_display_mode="all_meals")
    assert ok2.screen_display_mode == "all_meals"
    with pytest.raises(ValidationError):
        ConfigUpdateRequest(screen_display_mode="invalid_mode")


def test_source_table_name_validation():
    assert validate_table_name("hq_wy_special_records") == "hq_wy_special_records"
    assert validate_table_name("  custom_table_01 ") == "custom_table_01"
    for bad in ("hq; DROP TABLE x", "hq-table", "`hq`", "db.table", ""):
        with pytest.raises(ValueError):
            validate_table_name(bad)


def test_mysql_57_ddl_compatibility():
    db_src = Path(__file__).resolve().parent.parent / "backend" / "db.py"
    text = db_src.read_text(encoding="utf-8")
    assert "DEFAULT (CURRENT_DATE)" not in text


def test_config_update_system_enable_date_validation():
    ok_date = ConfigUpdateRequest(system_enable_date="2026-12-09")
    assert ok_date.system_enable_date == "2026-12-09"
    ok_empty = ConfigUpdateRequest(system_enable_date="  ")
    assert ok_empty.system_enable_date == ""
    with pytest.raises(ValidationError):
        ConfigUpdateRequest(system_enable_date="2026-99-99")


def test_app_db_type_validation():
    assert validate_app_db_type("mysql") == "mysql"
    assert validate_app_db_type("SQLITE") == "sqlite"
    with pytest.raises(ValueError):
        validate_app_db_type("postgres")


def test_parse_dt_and_sqlite_cursor_adapter():
    dt = datetime(2026, 12, 20, 12, 30, 45)
    assert _parse_dt(dt) == dt
    assert _parse_dt("2026-12-20 12:30:45") == dt
    assert _parse_dt("2026-12-20T12:30:45Z") == dt
    assert _parse_dt("2026-12-20") == datetime(2026, 12, 20, 0, 0, 0)
    assert _parse_dt(None) is None

    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    cur = SQLiteCursorAdapter(conn.cursor())
    cur.execute("CREATE TABLE t (id INTEGER PRIMARY KEY AUTOINCREMENT, d TEXT, ts TEXT, flag INTEGER)")
    cur.execute(
        "INSERT INTO t (d, ts, flag) VALUES (%s, %s, %s)",
        (date(2026, 12, 20), dt, True),
    )
    assert cur.lastrowid == 1
    cur.execute("SELECT * FROM t WHERE id = %s", (1,))
    row = cur.fetchone()
    assert row == {"id": 1, "d": "2026-12-20", "ts": "2026-12-20 12:30:45", "flag": 1}
    conn.close()
