"""阿根廷 MAG 缺口自愈回溯（backfill 合一进一键更新）的回归测试。

覆盖 _compute_backfill_dates 的四种判定路径（纯内存 sqlite，不触网络）：
1. 冷启动（空库 + 无游标）→ 回溯到 MAG_HISTORY_FLOOR
2. 库内已有数据 + 无游标 → 以数据最新日为基线，不得误判成冷启动
3. 有游标 → 从游标+1 天续跑（补中间缺口）
4. 游标已是今天 → 仍必须包含今天（保留每日重抓语义，捕获盘中更新）
"""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

import pytest

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.argentina_mag import (
    MAG_HISTORY_FLOOR,
    _compute_backfill_dates,
    _get_backfill_cursor,
    _set_backfill_cursor,
)

TODAY = date.today()


def _fresh_conn() -> sqlite3.Connection:
    """新建一个空的内存 DB（模拟冷启动）。"""
    return sqlite3.connect(":memory:")


def _seed_data(conn: sqlite3.Connection, latest: date) -> None:
    """在库内造一份已有数据（含 fecha 列），用于模拟"非冷启动"的既有库。"""
    conn.execute("CREATE TABLE mag_movimientos (col TEXT, en_pie REAL, fecha TEXT)")
    conn.execute(
        "INSERT INTO mag_movimientos VALUES (?, ?, ?)",
        ("Faena", 1200.0, latest.isoformat()),
    )
    conn.commit()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 场景 1：冷启动
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_cold_start_backfills_from_history_floor() -> None:
    """G1: 空库 + 无游标 → 从 MAG_HISTORY_FLOOR 逐日抓到今天（回溯到上游最早可用）。"""
    conn = _fresh_conn()
    try:
        days = _compute_backfill_dates(conn)
        assert days, "冷启动不应返回空列表"
        assert days[0] == MAG_HISTORY_FLOOR.strftime("%d/%m/%Y")
        assert days[-1] == TODAY.strftime("%d/%m/%Y")
        # 天数应与 floor→today 的自然日跨度一致
        expected = (TODAY - MAG_HISTORY_FLOOR).days + 1
        assert len(days) == expected
    finally:
        conn.close()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 场景 2：已有数据但无游标（本次引入游标时的迁移保护）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_existing_data_without_cursor_not_treated_as_cold_start() -> None:
    """G2: 库内已有数据 + 无游标 → 以数据最新日为基线，绝不能从头回溯整段历史。

    这是引入 mag_meta 游标表时的关键保护：否则既有库（有数据、无游标）
    会被误判为冷启动，导致一键更新一次性抓取十余年数据。
    """
    conn = _fresh_conn()
    try:
        yesterday = TODAY - timedelta(days=1)
        _seed_data(conn, yesterday)

        days = _compute_backfill_dates(conn)
        # 只应补 昨天+1 = 今天，而不是从 2015 开始
        assert days == [TODAY.strftime("%d/%m/%Y")], f"意外回溯了 {len(days)} 天"
        assert len(days) < 10, "疑似被误判为冷启动（天数异常偏多）"
    finally:
        conn.close()


def test_existing_data_older_than_cursor_gap_is_filled() -> None:
    """G3: 库内数据停更在 10 天前 + 无游标 → 应补这 10 天缺口（含今天）。"""
    conn = _fresh_conn()
    try:
        stale = TODAY - timedelta(days=10)
        _seed_data(conn, stale)

        days = _compute_backfill_dates(conn)
        expected_count = (TODAY - stale).days  # stale+1 .. today
        assert len(days) == expected_count
        assert days[0] == (stale + timedelta(days=1)).strftime("%d/%m/%Y")
        assert days[-1] == TODAY.strftime("%d/%m/%Y")
    finally:
        conn.close()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 场景 3/4：游标续跑
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_cursor_resumes_from_next_day() -> None:
    """G4: 有游标 → 从游标+1 天开始续跑，补中间缺口。"""
    conn = _fresh_conn()
    try:
        cursor_day = TODAY - timedelta(days=10)
        _set_backfill_cursor(conn, cursor_day)
        assert _get_backfill_cursor(conn) == cursor_day

        days = _compute_backfill_dates(conn)
        assert days[0] == (cursor_day + timedelta(days=1)).strftime("%d/%m/%Y")
        assert days[-1] == TODAY.strftime("%d/%m/%Y")
    finally:
        conn.close()


def test_cursor_at_today_still_includes_today() -> None:
    """G5: 游标已是今天 → 区间为空，但仍必须重抓今天以捕获盘中更新。

    幂等性由 INSERT OR IGNORE + row_hash 保证，重复抓取不产生重复行。
    """
    conn = _fresh_conn()
    try:
        _set_backfill_cursor(conn, TODAY)
        days = _compute_backfill_dates(conn)
        assert days == [TODAY.strftime("%d/%m/%Y")], "每日更新不得因游标已到今天而跳过今天"
    finally:
        conn.close()


def test_set_cursor_is_idempotent_and_self_sufficient() -> None:
    """G6: _set_backfill_cursor 可重复调用且自带建表（不依赖 fetch 先建 mag_meta）。"""
    conn = _fresh_conn()
    try:
        d1 = TODAY - timedelta(days=5)
        _set_backfill_cursor(conn, d1)
        _set_backfill_cursor(conn, TODAY)  # 覆盖
        assert _get_backfill_cursor(conn) == TODAY
    finally:
        conn.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
