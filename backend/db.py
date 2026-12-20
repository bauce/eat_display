"""MariaDB connection helpers and idempotent schema migration for extension tables."""

from __future__ import annotations

import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from typing import Any, Iterator

import pymysql
from pymysql.cursors import DictCursor

from backend.auth import hash_password
from backend.config import (
    APP_DB_TYPE,
    DB_CHARSET,
    DB_HOST,
    DB_NAME,
    DB_PASS,
    DB_PORT,
    DB_USER,
    IS_SEPARATE_SOURCE_DB,
    SOURCE_DB_CHARSET,
    SOURCE_DB_HOST,
    SOURCE_DB_NAME,
    SOURCE_DB_PASS,
    SOURCE_DB_PORT,
    SOURCE_DB_USER,
    SOURCE_TABLE_NAME,
    SQLITE_PATH,
)

_CREATE_EXT_INFO_SQL = """
CREATE TABLE `ext_info` (
  `id` BIGINT(20) NOT NULL AUTO_INCREMENT COMMENT '规则ID',
  `record_id` BIGINT(20) NULL DEFAULT NULL COMMENT '关联 hq_wy_special_records.id（手工新增时可为NULL）',
  `room_name` VARCHAR(50) NOT NULL COMMENT '房间号（如 A15、C08）',
  `eat_brief` VARCHAR(500) NOT NULL COMMENT '特殊用餐简写（大屏展示内容）',
  `meal_breakfast` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否含早餐（0否 1是）',
  `meal_lunch` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否含午餐（0否 1是）',
  `meal_dinner` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否含晚餐（0否 1是）',
  `is_recurring` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否循环（0单次/区间 1长期/周期循环）',
  `recur_weekdays` VARCHAR(20) NULL DEFAULT NULL COMMENT '循环星期（NULL表示每天，如 1,3,5）',
  `start_date` DATE NOT NULL COMMENT '生效开始日期',
  `end_date` DATE NULL DEFAULT NULL COMMENT '生效结束日期（长期循环时为NULL）',
  `is_enabled` TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否启用（1启用 0已停用/已清退）',
  `updated_by` VARCHAR(50) NULL DEFAULT NULL COMMENT '最后编辑管理员',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `modify_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_record_id` (`record_id`),
  KEY `idx_room_enabled` (`room_name`, `is_enabled`),
  KEY `idx_date_range` (`is_enabled`, `start_date`, `end_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci COMMENT='特殊用餐扩展规则表';
"""

_CREATE_EXT_ROOM_STATUS_SQL = """
CREATE TABLE IF NOT EXISTS `ext_room_status` (
  `room_name` VARCHAR(50) NOT NULL COMMENT '房间号',
  `cleared_at` DATETIME NOT NULL COMMENT '最近一次清退时间',
  `cleared_by` VARCHAR(50) NULL DEFAULT NULL COMMENT '操作人',
  `remark` VARCHAR(200) NULL DEFAULT NULL COMMENT '备注（如：人员已离开）',
  `modify_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`room_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci COMMENT='房间清退状态表';
"""

_CREATE_EXT_CONFIG_SQL = """
CREATE TABLE IF NOT EXISTS `ext_config` (
  `config_key` VARCHAR(100) NOT NULL COMMENT '配置键',
  `config_value` TEXT NOT NULL COMMENT '配置值（文本或JSON）',
  `description` VARCHAR(255) NULL DEFAULT NULL COMMENT '说明',
  `modify_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`config_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci COMMENT='系统配置与管理员表';
"""


_SQLITE_INIT_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS `ext_info` (
      `id` INTEGER PRIMARY KEY AUTOINCREMENT,
      `record_id` INTEGER NULL DEFAULT NULL,
      `room_name` TEXT NOT NULL,
      `eat_brief` TEXT NOT NULL,
      `meal_breakfast` INTEGER NOT NULL DEFAULT 0,
      `meal_lunch` INTEGER NOT NULL DEFAULT 0,
      `meal_dinner` INTEGER NOT NULL DEFAULT 0,
      `is_recurring` INTEGER NOT NULL DEFAULT 0,
      `recur_weekdays` TEXT NULL DEFAULT NULL,
      `start_date` TEXT NOT NULL,
      `end_date` TEXT NULL DEFAULT NULL,
      `is_enabled` INTEGER NOT NULL DEFAULT 1,
      `updated_by` TEXT NULL DEFAULT NULL,
      `create_time` TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
      `modify_time` TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    )
    """,
    "CREATE INDEX IF NOT EXISTS `idx_ext_info_record_id` ON `ext_info` (`record_id`)",
    "CREATE INDEX IF NOT EXISTS `idx_ext_info_room_enabled` ON `ext_info` (`room_name`, `is_enabled`)",
    "CREATE INDEX IF NOT EXISTS `idx_ext_info_date_range` ON `ext_info` (`is_enabled`, `start_date`, `end_date`)",
    """
    CREATE TABLE IF NOT EXISTS `ext_room_status` (
      `room_name` TEXT PRIMARY KEY,
      `cleared_at` TEXT NOT NULL,
      `cleared_by` TEXT NULL DEFAULT NULL,
      `remark` TEXT NULL DEFAULT NULL,
      `modify_time` TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS `ext_config` (
      `config_key` TEXT PRIMARY KEY,
      `config_value` TEXT NOT NULL,
      `description` TEXT NULL DEFAULT NULL,
      `modify_time` TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    )
    """,
)


def _adapt_sqlite_param(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bool):
        return int(value)
    return value


class SQLiteCursorAdapter:
    """Thin adapter exposing PyMySQL DictCursor-compatible methods over sqlite3.Cursor."""

    def __init__(self, cursor: sqlite3.Cursor) -> None:
        self._cursor = cursor

    def execute(self, sql: str, params: tuple[Any, ...] | list[Any] | None = None) -> SQLiteCursorAdapter:
        adapted_sql = sql.replace("%s", "?")
        if params is None:
            self._cursor.execute(adapted_sql)
        else:
            adapted_params = tuple(_adapt_sqlite_param(p) for p in params)
            self._cursor.execute(adapted_sql, adapted_params)
        return self

    def fetchone(self) -> dict[str, Any] | None:
        row = self._cursor.fetchone()
        return dict(row) if row is not None else None

    def fetchall(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._cursor.fetchall()]

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount

    @property
    def lastrowid(self) -> int | None:
        return self._cursor.lastrowid


def get_sqlite_connection() -> sqlite3.Connection:
    """Open a local SQLite connection for app extension tables with WAL mode enabled."""
    SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(SQLITE_PATH), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def get_connection() -> pymysql.connections.Connection:
    """Open a read-write PyMySQL connection to the MySQL/MariaDB app database."""
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASS,
        database=DB_NAME,
        charset=DB_CHARSET,
        cursorclass=DictCursor,
        autocommit=False,
        connect_timeout=5,
        read_timeout=15,
        write_timeout=15,
    )


@contextmanager
def db_cursor(commit: bool = False) -> Iterator[Any]:
    """Context manager yielding a DictCursor-like object for the configured app DB."""
    if APP_DB_TYPE == "sqlite":
        conn = get_sqlite_connection()
        try:
            raw_cursor = conn.cursor()
            try:
                yield SQLiteCursorAdapter(raw_cursor)
            finally:
                raw_cursor.close()
            if commit:
                conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return

    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            yield cursor
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_source_connection() -> pymysql.connections.Connection:
    """Open a read-only PyMySQL connection to the source database (MySQL 5.7+ / MariaDB)."""
    conn = pymysql.connect(
        host=SOURCE_DB_HOST,
        port=SOURCE_DB_PORT,
        user=SOURCE_DB_USER,
        password=SOURCE_DB_PASS,
        database=SOURCE_DB_NAME,
        charset=SOURCE_DB_CHARSET,
        cursorclass=DictCursor,
        autocommit=True,
        connect_timeout=5,
        read_timeout=15,
    )
    with conn.cursor() as cursor:
        cursor.execute("SET SESSION TRANSACTION READ ONLY")
    return conn


@contextmanager
def source_db_cursor() -> Iterator[DictCursor]:
    """Context manager yielding a read-only DictCursor on the source business database."""
    conn = get_source_connection()
    try:
        with conn.cursor() as cursor:
            yield cursor
    finally:
        conn.close()


def get_source_now() -> datetime:
    """Fetch current timestamp from the source DB server to avoid cross-host clock drift."""
    try:
        with source_db_cursor() as cursor:
            cursor.execute("SELECT NOW() AS now_dt")
            row = cursor.fetchone()
            if row and isinstance(row.get("now_dt"), datetime):
                return row["now_dt"].replace(microsecond=0)
    except Exception:
        pass
    return datetime.now().replace(microsecond=0)


def check_databases_health() -> dict[str, Any]:
    """Check connectivity to both the app DB and the read-only source DB."""
    app_info: dict[str, Any] = {"ok": False}
    src_info: dict[str, Any] = {"ok": False}

    try:
        with db_cursor() as cursor:
            if APP_DB_TYPE == "sqlite":
                cursor.execute("SELECT sqlite_version() AS ver")
                row = cursor.fetchone()
                app_info = {
                    "ok": True,
                    "engine": "sqlite",
                    "version": row["ver"] if row else None,
                    "path": str(SQLITE_PATH),
                }
            else:
                cursor.execute("SELECT VERSION() AS ver")
                row = cursor.fetchone()
                app_info = {
                    "ok": True,
                    "engine": "mysql",
                    "version": row["ver"] if row else None,
                }
    except Exception as exc:
        app_info = {"ok": False, "engine": APP_DB_TYPE, "error": type(exc).__name__}

    try:
        with source_db_cursor() as cursor:
            cursor.execute("SELECT VERSION() AS ver")
            row = cursor.fetchone()
            cursor.execute(f"SELECT 1 AS ok FROM `{SOURCE_TABLE_NAME}` LIMIT 1")
            cursor.fetchone()
            src_info = {"ok": True, "version": row["ver"] if row else None}
    except Exception as exc:
        src_info = {"ok": False, "error": type(exc).__name__}

    overall = "ok" if (app_info["ok"] and src_info["ok"]) else "degraded"
    return {
        "status": overall,
        "separate_source_db": IS_SEPARATE_SOURCE_DB,
        "app_db": app_info,
        "source_db": src_info,
    }


def _migrate_ext_info(cursor: DictCursor) -> None:
    """Ensure `ext_info` has the full rule schema without disturbing existing rows if present."""
    cursor.execute(
        """
        SELECT COLUMN_NAME
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'ext_info'
        """,
        (DB_NAME,),
    )
    cols = {row["COLUMN_NAME"] for row in cursor.fetchall()}

    if not cols:
        cursor.execute(_CREATE_EXT_INFO_SQL)
        return

    if "record_id" not in cols:
        cursor.execute("SELECT COUNT(*) AS cnt FROM `ext_info`")
        cnt = int(cursor.fetchone()["cnt"])
        if cnt == 0:
            cursor.execute("DROP TABLE `ext_info`")
            cursor.execute(_CREATE_EXT_INFO_SQL)
        else:
            cursor.execute(
                """
                ALTER TABLE `ext_info`
                  MODIFY COLUMN `id` BIGINT(20) NOT NULL AUTO_INCREMENT,
                  ADD COLUMN `record_id` BIGINT(20) NULL DEFAULT NULL AFTER `id`,
                  ADD COLUMN `room_name` VARCHAR(50) NOT NULL DEFAULT '' AFTER `record_id`,
                  MODIFY COLUMN `eat_brief` VARCHAR(500) NOT NULL,
                  ADD COLUMN `meal_breakfast` TINYINT(1) NOT NULL DEFAULT 0 AFTER `eat_brief`,
                  ADD COLUMN `meal_lunch` TINYINT(1) NOT NULL DEFAULT 0 AFTER `meal_breakfast`,
                  ADD COLUMN `meal_dinner` TINYINT(1) NOT NULL DEFAULT 0 AFTER `meal_lunch`,
                  ADD COLUMN `is_recurring` TINYINT(1) NOT NULL DEFAULT 0 AFTER `meal_dinner`,
                  ADD COLUMN `recur_weekdays` VARCHAR(20) NULL DEFAULT NULL AFTER `is_recurring`,
                  ADD COLUMN `start_date` DATE NULL DEFAULT NULL AFTER `recur_weekdays`,
                  ADD COLUMN `end_date` DATE NULL DEFAULT NULL AFTER `start_date`,
                  ADD COLUMN `is_enabled` TINYINT(1) NOT NULL DEFAULT 1 AFTER `end_date`,
                  ADD COLUMN `updated_by` VARCHAR(50) NULL DEFAULT NULL AFTER `is_enabled`,
                  ADD COLUMN `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP AFTER `updated_by`,
                  ADD COLUMN `modify_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP AFTER `create_time`,
                  ADD KEY `idx_record_id` (`record_id`),
                  ADD KEY `idx_room_enabled` (`room_name`, `is_enabled`),
                  ADD KEY `idx_date_range` (`is_enabled`, `start_date`, `end_date`)
                """
            )
            cursor.execute("UPDATE `ext_info` SET `start_date` = CURDATE() WHERE `start_date` IS NULL")
            cursor.execute("ALTER TABLE `ext_info` MODIFY COLUMN `start_date` DATE NOT NULL")


def _seed_default_config(cursor: DictCursor) -> None:
    """Seed initial config entries and default admin account (admin/admin123) idempotently."""
    default_admins = json.dumps(
        [
            {
                "username": "admin",
                "display_name": "系统管理员",
                "password_hash": hash_password("admin123"),
                "role": "superadmin",
                "is_default_password": True,
            }
        ],
        ensure_ascii=False,
    )
    default_windows = json.dumps(
        {
            "breakfast": ["06:00", "09:30"],
            "lunch": ["10:00", "14:00"],
            "dinner": ["14:00", "21:00"],
        },
        ensure_ascii=False,
    )

    defaults = [
        ("admin_accounts", default_admins, "管理员账号列表（JSON）"),
        ("session_secret", secrets.token_hex(32), "后台登录会话签名密钥"),
        ("screen_title", "特殊用餐信息展示大屏", "大屏顶部展示标题"),
        ("meal_time_windows", default_windows, "早中晚餐次时段配置（用于大屏高亮当前餐次）"),
        ("refresh_interval_sec", "30", "大屏自动刷新间隔（秒）"),
        ("default_admin_days", "7", "管理后台默认查看最近天数"),
        (
            "show_unconfigured_on_screen",
            "true",
            "原表已执行(status=2)但未整理简写的记录是否按智能提取兜底上屏",
        ),
        ("screen_theme", "dark", "大屏默认主题（dark / light / system）"),
        ("screen_font_scale", "1.0", "大屏默认字号缩放比例"),
        (
            "screen_display_mode",
            "current_meal",
            "大屏默认展示模式（current_meal仅当前最近一餐 / all_meals三餐全览）",
        ),
        (
            "system_deployed_date",
            date.today().isoformat(),
            "系统首次部署日期（YYYY-MM-DD），用于计算默认启用时间",
        ),
        (
            "system_enable_date",
            "",
            "系统启用日期（YYYY-MM-DD），过滤此日期前的原表遗留数据；留空默认部署前7天",
        ),
    ]

    insert_prefix = "INSERT OR IGNORE" if APP_DB_TYPE == "sqlite" else "INSERT IGNORE"
    for key, val, desc in defaults:
        cursor.execute(
            f"""
            {insert_prefix} INTO `ext_config` (`config_key`, `config_value`, `description`)
            VALUES (%s, %s, %s)
            """,
            (key, val, desc),
        )


def _init_sqlite_tables(cursor: Any) -> None:
    """Create SQLite extension tables and indexes idempotently."""
    for stmt in _SQLITE_INIT_STATEMENTS:
        cursor.execute(stmt)


def init_db() -> None:
    """Initialize and migrate extension tables without touching `hq_wy_special_records`."""
    with db_cursor(commit=True) as cursor:
        if APP_DB_TYPE == "sqlite":
            _init_sqlite_tables(cursor)
        else:
            _migrate_ext_info(cursor)
            cursor.execute(_CREATE_EXT_ROOM_STATUS_SQL)
            cursor.execute(_CREATE_EXT_CONFIG_SQL)
        _seed_default_config(cursor)
