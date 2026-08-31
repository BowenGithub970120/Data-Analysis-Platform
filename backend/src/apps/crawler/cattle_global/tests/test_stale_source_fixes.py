"""回归测试：陈旧源修复（FAOSTAT 解析上限 / Eurostat completed 冻结 TTL）。

覆盖 2026-08-31 修复的三处根因中可单测的两处：
- A) faostat_adapter._YEAR_MAX 由硬编码 2024 改为 datetime.now().year
- B) eurostat_agri._slice_done 增加 ttl_days 避免 completed=1 永久冻结切片

（C) euro_milk_price 停更白名单豁免已同步进 test_data_integrity.FRESHNESS_WHITELIST。）
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.eurostat_agri import (
    _slice_done,
)
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.faostat_adapter import (
    _YEAR_MAX,
    _YEAR_MIN,
)


def test_faostat_year_max_is_dynamic_not_hardcoded():
    """_YEAR_MAX 必须动态取当前年份，不能回退为硬编码 2024。"""
    assert datetime.now().year == _YEAR_MAX, (
        f"_YEAR_MAX 应为当前年份 {datetime.now().year}，实际 {_YEAR_MAX}（疑似回退硬编码 2024）"
    )
    assert _YEAR_MAX > 2024, "_YEAR_MAX 必须大于 2024，否则 FAOSTAT Trade 解析静默截断"
    assert _YEAR_MIN < _YEAR_MAX


def _make_fetch_state() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE fetch_state("
        "source TEXT, dataset TEXT, slice_key TEXT, completed INTEGER, "
        "row_count INTEGER, updated_at TEXT, last_data_date TEXT, "
        "PRIMARY KEY(source, dataset, slice_key))"
    )
    return conn


def _insert_state(conn, *, completed: int, days_ago: int | None = None, updated_at: str | None = None):
    if updated_at is None and days_ago is not None:
        updated_at = (datetime.now() - timedelta(days=days_ago)).strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        "INSERT INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at,last_data_date)"
        " VALUES('europe_agri','ds','ds',?,10,?,?)",
        (completed, updated_at, ""),
    )


def test_eurostat_slice_done_skips_recently_completed():
    """completed=1 且 updated_at 距今 < 30 天 → 视为已完成跳过。"""
    conn = _make_fetch_state()
    _insert_state(conn, completed=1, days_ago=5)
    assert _slice_done(conn, "europe_agri", "ds", "ds") is True


def test_eurostat_slice_done_refetches_expired_completed():
    """completed=1 但 updated_at 距今 > 30 天 → 允许重抓（捕获迟到修订/上游恢复）。"""
    conn = _make_fetch_state()
    _insert_state(conn, completed=1, days_ago=40)
    assert _slice_done(conn, "europe_agri", "ds", "ds") is False


def test_eurostat_slice_done_refetches_not_completed():
    """completed=0 → 必须重抓。"""
    conn = _make_fetch_state()
    _insert_state(conn, completed=0, days_ago=0)
    assert _slice_done(conn, "europe_agri", "ds", "ds") is False


def test_eurostat_slice_done_refetches_null_updated_at():
    """completed=1 但 updated_at 为 NULL/空 → 安全降级为允许重抓（不误判跳过）。"""
    conn = _make_fetch_state()
    conn.execute(
        "INSERT INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at,last_data_date)"
        " VALUES('europe_agri','ds','ds',1,10,NULL,'')"
    )
    assert _slice_done(conn, "europe_agri", "ds", "ds") is False
