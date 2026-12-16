"""Environment configuration loaded from the workspace .env file."""

from __future__ import annotations

import os
import re
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(dotenv_path=ENV_PATH)

_TABLE_NAME_RE = re.compile(r"^[A-Za-z0-9_]+$")


def _env_str(key: str, default: str) -> str:
    val = os.getenv(key)
    if val is None:
        return default
    stripped = val.strip()
    return stripped if stripped else default


def validate_table_name(name: str) -> str:
    """Validate SQL identifier characters for safe backtick interpolation."""
    cleaned = name.strip()
    if not _TABLE_NAME_RE.match(cleaned):
        raise ValueError(f"Invalid SOURCE_TABLE_NAME: {name!r}")
    return cleaned


# 1. App read-write database (stores ext_info, ext_room_status, ext_config)
DB_HOST: str = _env_str("DB_HOST", "127.0.0.1")
DB_PORT: int = int(_env_str("DB_PORT", "3306"))
DB_NAME: str = _env_str("DB_NAME", "eat_man")
DB_USER: str = _env_str("DB_USER", "root")
DB_PASS: str = os.getenv("DB_PASS", "")
DB_CHARSET: str = _env_str("DB_CHARSET", "utf8mb4")

# 2. Source read-only database (reads hq_wy_special_records; falls back to DB_* when unset)
HAS_SEPARATE_SOURCE_DB: bool = any(
    bool((os.getenv(k) or "").strip())
    for k in ("SOURCE_DB_HOST", "SOURCE_DB_PORT", "SOURCE_DB_NAME", "SOURCE_DB_USER")
)
SOURCE_DB_HOST: str = _env_str("SOURCE_DB_HOST", DB_HOST)
SOURCE_DB_PORT: int = int(_env_str("SOURCE_DB_PORT", str(DB_PORT)))
SOURCE_DB_NAME: str = _env_str("SOURCE_DB_NAME", DB_NAME)
SOURCE_DB_USER: str = _env_str("SOURCE_DB_USER", DB_USER)
if "SOURCE_DB_PASS" in os.environ and (
    os.environ["SOURCE_DB_PASS"] != "" or HAS_SEPARATE_SOURCE_DB
):
    SOURCE_DB_PASS: str = os.environ["SOURCE_DB_PASS"]
else:
    SOURCE_DB_PASS = DB_PASS
SOURCE_DB_CHARSET: str = _env_str("SOURCE_DB_CHARSET", DB_CHARSET)
SOURCE_TABLE_NAME: str = validate_table_name(
    _env_str("SOURCE_TABLE_NAME", "hq_wy_special_records")
)
IS_SEPARATE_SOURCE_DB: bool = (
    SOURCE_DB_HOST,
    SOURCE_DB_PORT,
    SOURCE_DB_NAME,
) != (DB_HOST, DB_PORT, DB_NAME)

APP_PORT: int = int(_env_str("APP_PORT", "8000"))
FRONTEND_DIST_DIR: Path = BASE_DIR / "frontend" / "dist"
