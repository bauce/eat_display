"""Room sorting, date matching, and offline special-dining suggest parser."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

_ROOM_PATTERN = re.compile(r"^([A-Za-z]+)\s*-?\s*(\d+)(.*)$")
_NUMERIC_ROOM_PATTERN = re.compile(r"^(\d+)(.*)$")

# Matches e.g. "2025年6月10日", "6月13、14日", "5月31日", "6月13-15日"
_DATE_SPAN_PATTERN = re.compile(
    r"(?:(\d{4})\s*年\s*)?(\d{1,2})\s*月\s*(\d{1,2})(?:\s*[、,，\-~至到]\s*(?:(\d{1,2})\s*月\s*)?(\d{1,2}))?\s*[日号]?"
)

_RECURRING_KEYWORDS = ("每天", "每日", "长期", "今后", "以后", "一直", "持续")
_OPEN_FROM_PATTERN = re.compile(r"自\s*(?:\d{4}\s*年\s*)?\d{1,2}\s*月\s*\d{1,2}\s*[日号]?\s*起")


def normalize_room_name(room_name: str | None) -> str:
    """Normalize room name by trimming whitespace and uppercasing letters."""
    if not room_name:
        return ""
    return room_name.strip().upper()


def parse_room_sort_key(room_name: str | None) -> tuple[Any, ...]:
    """Return a deterministic sort key: ABC letter prefix first, then integer room number."""
    raw = (room_name or "").strip()
    upper = raw.upper()
    m = _ROOM_PATTERN.match(upper)
    if m:
        prefix, num_str, suffix = m.groups()
        return (0, prefix, int(num_str), suffix.strip(), upper)

    m_num = _NUMERIC_ROOM_PATTERN.match(upper)
    if m_num:
        num_str, suffix = m_num.groups()
        return (1, "", int(num_str), suffix.strip(), upper)

    return (2, upper, 0, "", upper)


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _extract_dates(clause: str, fallback_date: date) -> tuple[date, date | None, bool]:
    """Extract (start_date, end_date, has_explicit_date_range) from a Chinese dining clause."""
    has_open_from = bool(_OPEN_FROM_PATTERN.search(clause))
    has_recurring_kw = any(kw in clause for kw in _RECURRING_KEYWORDS)
    has_every_meal = "每餐" in clause or "三餐" in clause

    m = _DATE_SPAN_PATTERN.search(clause)
    if m:
        year_s, start_m_s, start_d_s, end_m_s, end_d_s = m.groups()
        year = int(year_s) if year_s else fallback_date.year
        start_month = int(start_m_s)
        start_day = int(start_d_s)

        # Infer cross-year wrap when month is far behind apply_date
        if not year_s and start_month < fallback_date.month - 6:
            year += 1

        start_dt = _safe_date(year, start_month, start_day) or fallback_date

        if end_d_s:
            end_month = int(end_m_s) if end_m_s else start_month
            end_day = int(end_d_s)
            end_year = year + 1 if end_month < start_month else year
            end_dt = _safe_date(end_year, end_month, end_day) or start_dt
            return start_dt, end_dt, True

        if has_open_from or has_recurring_kw:
            return start_dt, None, False
        return start_dt, start_dt, False

    if has_open_from or has_recurring_kw or has_every_meal:
        return fallback_date, None, False
    return fallback_date, fallback_date, False


def _extract_meals(clause: str) -> tuple[int, int, int]:
    """Determine (breakfast, lunch, dinner) flags from a clause."""
    if any(kw in clause for kw in ("每餐", "三餐", "早中晚", "一日三餐", "饭菜")):
        return (1, 1, 1)

    b = 1 if any(kw in clause for kw in ("早餐", "早饭", "早上", "早晨")) else 0
    l = 1 if any(kw in clause for kw in ("午餐", "午饭", "中午", "中餐")) else 0
    d = 1 if any(kw in clause for kw in ("晚餐", "晚饭", "晚上")) else 0

    if b == 0 and l == 0 and d == 0:
        return (1, 1, 1)
    return (b, l, d)


def _clean_brief(clause: str) -> str:
    """Strip boilerplate application phrasing to yield a concise display brief."""
    text = clause.strip()
    # Remove trailing polite closures
    text = re.sub(r"[，,。；;\s]*(?:望予批准|特此申请|谢谢|请予安排|请配合)[。！!]*$", "", text)
    # Remove leading request phrases
    text = re.sub(r"^(?:该对象|本对象|对象)?(?:申请|请求|请于|请今天|请于今天|请给|请为|请)", "", text).strip()
    # Remove "自xxxx年xx月xx日起" or "今天（5月31日）" or date spans at start
    text = re.sub(r"^自\s*(?:\d{4}\s*年\s*)?\d{1,2}\s*月\s*\d{1,2}\s*[日号]?\s*起[，,\s]*", "", text)
    text = re.sub(
        r"^(?:今天\s*[（(]?)?(?:\d{4}\s*年\s*)?\d{1,2}\s*月\s*\d{1,2}(?:\s*[、,，\-~至到]\s*(?:\d{1,2}\s*月\s*)?\d{1,2})?\s*[日号]?[）)]?\s*[，,\s]*",
        "",
        text,
    )
    # Remove room/object/meal prefixes
    text = re.sub(r"^(?:[A-Za-z]{1,3}\s*\d{1,4}\s*)?(?:对象|该对象)\s*", "", text)
    text = re.sub(r"^(?:每天|每日|今后|以后|长期)\s*", "", text)
    text = re.sub(r"^(?:每餐|三餐|早中晚|早餐|早饭|早上|午餐|午饭|中午|中餐|晚餐|晚饭|晚上)\s*[，,]*\s*", "", text)
    text = re.sub(r"^(?:为|给)?(?:该对象|对象)\s*", "", text)
    text = re.sub(r"^(?:将)?(?:对象)?", "", text)
    text = text.strip(" ，,。；;：:")

    if len(text) < 2:
        return clause.strip().strip("。；;")
    return text


def _split_clauses(suggest: str) -> list[str]:
    """Split multi-line or multi-sentence suggest text into distinct rule clauses."""
    raw_lines = [line.strip() for line in re.split(r"[\r\n]+", suggest) if line.strip()]
    clauses: list[str] = []
    for line in raw_lines:
        parts = [
            p.strip()
            for p in re.split(r"(?<=[。；;])\s*(?=(?:请|申请|该对象|自?\d))", line)
            if p.strip()
        ]
        clauses.extend(parts or [line])
    return clauses


def parse_suggest_rules(suggest: str | None, apply_date: date | datetime | None) -> list[dict[str, Any]]:
    """Parse raw `suggest` text into 1 or more structured special-dining rule drafts."""
    if isinstance(apply_date, datetime):
        base_date = apply_date.date()
    elif isinstance(apply_date, date):
        base_date = apply_date
    else:
        base_date = date.today()

    raw = (suggest or "").strip()
    if not raw:
        return [
            {
                "eat_brief": "特殊用餐（无详情）",
                "meal_breakfast": 1,
                "meal_lunch": 1,
                "meal_dinner": 1,
                "is_recurring": 0,
                "recur_weekdays": None,
                "start_date": base_date,
                "end_date": base_date,
            }
        ]

    clauses = _split_clauses(raw)
    rules: list[dict[str, Any]] = []
    for clause in clauses:
        start_dt, end_dt, has_explicit_range = _extract_dates(clause, base_date)
        b, l, d = _extract_meals(clause)

        has_open_from = bool(_OPEN_FROM_PATTERN.search(clause))
        has_recurring_kw = any(kw in clause for kw in _RECURRING_KEYWORDS)
        has_every_meal = "每餐" in clause or "三餐" in clause
        # Open-ended recurring when explicit "自...起" / "每天" / "长期" or "每餐" without a bounded date range
        is_recurring = 1 if (has_open_from or has_recurring_kw or (has_every_meal and not has_explicit_range and not _DATE_SPAN_PATTERN.search(clause))) else 0
        if is_recurring == 1 and end_dt == start_dt and not has_explicit_range:
            end_dt = None

        brief = _clean_brief(clause)
        rules.append(
            {
                "eat_brief": brief,
                "meal_breakfast": b,
                "meal_lunch": l,
                "meal_dinner": d,
                "is_recurring": is_recurring,
                "recur_weekdays": None,
                "start_date": start_dt,
                "end_date": end_dt,
            }
        )
    return rules


def rule_matches_date(rule: dict[str, Any], target_date: date) -> bool:
    """Return True if an ext_info rule is enabled and active on `target_date`."""
    if int(rule.get("is_enabled", 1)) != 1:
        return False

    start_val = rule.get("start_date")
    if isinstance(start_val, datetime):
        start_dt = start_val.date()
    elif isinstance(start_val, str):
        start_dt = date.fromisoformat(start_val[:10])
    elif isinstance(start_val, date):
        start_dt = start_val
    else:
        return False

    if target_date < start_dt:
        return False

    end_val = rule.get("end_date")
    if end_val is not None and end_val != "":
        if isinstance(end_val, datetime):
            end_dt = end_val.date()
        elif isinstance(end_val, str):
            end_dt = date.fromisoformat(end_val[:10])
        else:
            end_dt = end_val
        if target_date > end_dt:
            return False

    if int(rule.get("is_recurring", 0)) == 1:
        weekdays_raw = (rule.get("recur_weekdays") or "").strip()
        if weekdays_raw:
            allowed = {item.strip() for item in weekdays_raw.split(",") if item.strip()}
            if str(target_date.isoweekday()) not in allowed:
                return False

    return True
