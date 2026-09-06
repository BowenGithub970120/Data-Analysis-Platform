"""增量获取工具模块 —— 统一管理数据源的增量状态。

提供三类增量能力：
1. 日期增量：查询目标表 MAX(date)，仅获取新数据
2. HTTP 头增量：通过 ETag/Last-Modified 判断远程文件是否变更
3. 时间窗口增量：记录上次获取时间，避免短时间内重复调用 API

使用方式：
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
        get_last_date,
        should_skip_api_call,
        check_remote_file_changed,
        record_fetch_meta,
    )

    # 日期增量
    last_date = get_last_date(conn, "us_drought_monitor", "week_start")
    if last_date and not full_refresh:
        # 只获取 last_date 之后的数据
        start_date = last_date
    else:
        start_date = "2000-01-01"

    # HTTP 头增量（文件下载类）
    changed, etag, last_mod = await check_remote_file_changed(session, url, conn, "wb_pink_sheet")
    if not changed and not full_refresh:
        logger.info("文件未变更，跳过下载")
        return {"inserted": 0, "skipped": 1, "errors": 0}
"""

from __future__ import annotations

import asyncio
import logging
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

# SQLite 合法标识符正则：字母/数字/下划线，不能以数字开头
_SQL_IDENTIFIER_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")


def _is_safe_identifier(name: str) -> bool:
    """验证标识符是否为合法 SQLite 标识符（防注入）。"""
    return bool(_SQL_IDENTIFIER_RE.match(name))


# ━━━ fetch_state 元数据表 DDL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_FETCH_STATE_DDL: str = """
CREATE TABLE IF NOT EXISTS _fetch_state (
    source_name TEXT PRIMARY KEY,
    last_fetch_at TEXT NOT NULL DEFAULT (datetime('now')),
    last_date TEXT,
    etag TEXT,
    last_modified TEXT,
    row_count INTEGER DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
)
"""


def ensure_fetch_state_table(conn: sqlite3.Connection) -> None:
    """确保 _fetch_state 表存在。"""
    conn.execute(_FETCH_STATE_DDL)
    conn.commit()


# ━━━ 日期增量 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def get_last_date(
    conn: sqlite3.Connection,
    table: str,
    date_col: str = "date",
    where_clause: str = "",
    where_params: tuple = (),
) -> str | None:
    """查询目标表中最大的日期值。

    Args:
        conn: SQLite 连接
        table: 目标表名
        date_col: 日期列名（默认 "date"）
        where_clause: 可选的 WHERE 条件（不含 WHERE 关键字）
        where_params: WHERE 条件参数

    Returns:
        最大日期字符串（如 "2024-06-01"）；若表为空、表不存在、指定的日期列
        不存在或发生错误，则返回 None（绝不会返回列名字面量）。
    """
    if not _is_safe_identifier(table):
        logger.warning("get_last_date: unsafe table name %r", table)
        return None
    if not _is_safe_identifier(date_col):
        logger.warning("get_last_date: unsafe column name %r", date_col)
        return None
    try:
        # 检查表是否存在
        cur = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (table,),
        )
        if cur.fetchone() is None:
            return None

        # 校验日期列是否真实存在。若 date_col 在表中不存在，SQLite 会把
        # "date_col" 当作字符串字面量处理，使 MAX("date_col") 返回列名本身
        # （如 MAX("date") 返回 'date'），进而污染调用方。列缺失时直接返回 None。
        columns = {row[1] for row in conn.execute(f'PRAGMA table_info("{table}")').fetchall()}
        if date_col not in columns:
            logger.warning(
                "get_last_date: column %r not found in table %r, returning None",
                date_col,
                table,
            )
            return None

        sql = f'SELECT MAX("{date_col}") FROM "{table}"'
        if where_clause:
            sql += f" WHERE {where_clause}"

        cur = conn.execute(sql, where_params)
        result = cur.fetchone()
        return result[0] if result and result[0] else None
    except sqlite3.Error as exc:
        logger.debug("get_last_date(%s.%s) error: %s", table, date_col, exc)
        return None


def get_last_year(
    conn: sqlite3.Connection,
    table: str,
    year_col: str = "year",
) -> int | None:
    """查询目标表中最大的年份值。

    Args:
        conn: SQLite 连接
        table: 目标表名
        year_col: 年份列名（默认 "year"）

    Returns:
        最大年份整数，如果表为空或不存在则返回 None
    """
    if not _is_safe_identifier(table):
        logger.warning("get_last_year: unsafe table name %r", table)
        return None
    if not _is_safe_identifier(year_col):
        logger.warning("get_last_year: unsafe column name %r", year_col)
        return None
    try:
        cur = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (table,),
        )
        if cur.fetchone() is None:
            return None

        cur = conn.execute(f'SELECT MAX("{year_col}") FROM "{table}"')
        result = cur.fetchone()
        if result and result[0] is not None:
            return int(result[0])
        return None
    except (sqlite3.Error, TypeError, ValueError) as exc:
        logger.debug("get_last_year(%s.%s) error: %s", table, year_col, exc)
        return None


# ━━━ 时间窗口增量 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def should_skip_api_call(
    conn: sqlite3.Connection,
    source_name: str,
    min_interval_hours: int = 6,
) -> bool:
    """检查是否在最小间隔时间内已调用过 API。

    用于避免短时间内重复调用同一 API（如每小时调度时跳过最近已获取的数据源）。

    Args:
        conn: SQLite 连接
        source_name: 数据源标识符
        min_interval_hours: 最小间隔小时数（默认 6 小时）

    Returns:
        True 表示应跳过（最近已获取），False 表示可以获取
    """
    ensure_fetch_state_table(conn)

    cur = conn.execute(
        "SELECT last_fetch_at FROM _fetch_state WHERE source_name = ?",
        (source_name,),
    )
    row = cur.fetchone()
    if not row or not row[0]:
        return False

    try:
        last_fetch = datetime.fromisoformat(row[0].replace("Z", "+00:00"))
        if last_fetch.tzinfo is None:
            last_fetch = last_fetch.replace(tzinfo=timezone.utc)

        now = datetime.now(timezone.utc)
        elapsed = now - last_fetch
        if elapsed < timedelta(hours=min_interval_hours):
            logger.info(
                "%s: last fetch was %s ago (< %dh), skipping",
                source_name,
                elapsed,
                min_interval_hours,
            )
            return True
    except (ValueError, TypeError) as exc:
        logger.debug("should_skip_api_call(%s) parse error: %s", source_name, exc)

    return False


def record_fetch_meta(
    conn: sqlite3.Connection,
    source_name: str,
    last_date: str | None = None,
    etag: str | None = None,
    last_modified: str | None = None,
    row_count: int | None = None,
) -> None:
    """记录数据源的获取元数据。

    Args:
        conn: SQLite 连接
        source_name: 数据源标识符
        last_date: 本次获取的最新日期
        etag: HTTP ETag 值
        last_modified: HTTP Last-Modified 值
        row_count: 目标表当前行数
    """
    ensure_fetch_state_table(conn)

    # 构建动态 SET 子句
    updates: list[str] = ["last_fetch_at = datetime('now')", "updated_at = datetime('now')"]
    set_params: list[Any] = []

    if last_date is not None:
        updates.append("last_date = ?")
        set_params.append(last_date)
    if etag is not None:
        updates.append("etag = ?")
        set_params.append(etag)
    if last_modified is not None:
        updates.append("last_modified = ?")
        set_params.append(last_modified)
    if row_count is not None:
        updates.append("row_count = ?")
        set_params.append(row_count)

    # INSERT VALUES 的第一个参数是 source_name，SET 子句的参数在后
    params: list[Any] = [source_name] + set_params

    conn.execute(
        f"INSERT INTO _fetch_state (source_name, last_fetch_at, updated_at) "
        f"VALUES (?, datetime('now'), datetime('now')) "
        f"ON CONFLICT(source_name) DO UPDATE SET {', '.join(updates)}",
        params,
    )
    conn.commit()


# ━━━ HTTP 头增量 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def check_remote_file_changed(
    session: aiohttp.ClientSession,
    url: str,
    conn: sqlite3.Connection,
    source_name: str,
    proxy_url: str | None = None,
) -> tuple[bool, str | None, str | None]:
    """通过 HTTP HEAD 请求检查远程文件是否已变更。

    比较 ETag 和 Last-Modified 头与上次下载时记录的值。

    Args:
        session: aiohttp 会话
        url: 远程文件 URL
        conn: SQLite 连接
        source_name: 数据源标识符
        proxy_url: 代理 URL

    Returns:
        (changed, etag, last_modified)
        - changed: True 表示文件已变更或无法判断（应下载）
        - etag: 当前 ETag 值
        - last_modified: 当前 Last-Modified 值
    """
    ensure_fetch_state_table(conn)

    # 读取上次记录的 ETag 和 Last-Modified
    cur = conn.execute(
        "SELECT etag, last_modified FROM _fetch_state WHERE source_name = ?",
        (source_name,),
    )
    row = cur.fetchone()
    cached_etag = row[0] if row else None
    cached_last_mod = row[1] if row else None

    try:
        async with session.head(url, proxy=proxy_url, allow_redirects=True) as resp:
            if resp.status != 200:
                logger.debug("%s: HEAD request returned %d, will download", source_name, resp.status)
                return True, None, None

            current_etag = resp.headers.get("ETag")
            current_last_mod = resp.headers.get("Last-Modified")

            # 如果有 ETag 且与缓存一致，文件未变更
            if current_etag and cached_etag and current_etag == cached_etag:
                logger.info("%s: ETag unchanged (%s), skipping download", source_name, current_etag)
                return False, current_etag, current_last_mod

            # 如果有 Last-Modified 且与缓存一致，文件未变更
            if current_last_mod and cached_last_mod and current_last_mod == cached_last_mod:
                logger.info("%s: Last-Modified unchanged (%s), skipping download", source_name, current_last_mod)
                return False, current_etag, current_last_mod

            # 无法比较或已变更
            return True, current_etag, current_last_mod

    except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
        logger.debug("%s: HEAD request failed (%s), will download", source_name, exc)
        return True, None, None


# ━━━ 辅助：代理配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def get_proxy() -> str | None:
    """从环境变量获取代理 URL。"""
    import os

    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()
    return os.environ.get("PROXY_HTTP") or os.environ.get("HTTP_PROXY") or None


# ━━━ 辅助：日期计算 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def date_offset(date_str: str, days: int) -> str:
    """将日期字符串偏移指定天数。

    Args:
        date_str: 日期字符串（YYYY-MM-DD 格式）
        days: 偏移天数（正数=未来，负数=过去）

    Returns:
        偏移后的日期字符串
    """
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        return (dt + timedelta(days=days)).strftime("%Y-%m-%d")
    except ValueError:
        return date_str


def today_str() -> str:
    """返回当前 UTC 日期字符串（YYYY-MM-DD）。"""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def now_iso() -> str:
    """返回当前 UTC 时间的 ISO 格式字符串。"""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
