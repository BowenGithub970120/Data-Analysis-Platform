"""MARS Adapter 单元测试 (P0-4.B2)。

测试 mars_adapter.py (740行) 的核心纯函数：
  - _safe_str / _safe_float / _safe_int: 安全类型转换
  - _insert_by_table: 表名路由
  - DDL 创建: 4 张 mars_* 表结构验证
  - _insert_boxed_beef / _insert_feeder_cattle / _insert_weekly_slaughter / _insert_feedlot_cost

所有测试使用 in-memory SQLite，不依赖网络/外部 API。
"""

from __future__ import annotations

import sqlite3
from typing import Any

import pytest

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.mars_adapter import (
    _MARS_BOXED_BEEF_DDL,
    _MARS_FEEDER_CATTLE_DDL,
    _MARS_FEEDLOT_COST_DDL,
    _MARS_WEEKLY_SLAUGHTER_DDL,
    _insert_boxed_beef,
    _insert_by_table,
    _insert_feeder_cattle,
    _insert_feedlot_cost,
    _insert_weekly_slaughter,
    _safe_float,
    _safe_int,
    _safe_str,
)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Fixtures
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.fixture
def conn() -> sqlite3.Connection:
    """创建 in-memory SQLite 连接，包含所有 mars_* 表。"""
    c = sqlite3.connect(":memory:")
    c.execute("PRAGMA journal_mode=WAL")
    c.execute(_MARS_BOXED_BEEF_DDL)
    c.execute(_MARS_FEEDER_CATTLE_DDL)
    c.execute(_MARS_WEEKLY_SLAUGHTER_DDL)
    c.execute(_MARS_FEEDLOT_COST_DDL)
    c.commit()
    return c


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# _safe_str
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSafeStr:
    """_safe_str — 安全字符串转换。"""

    def test_returns_string_as_is(self) -> None:
        """正常字符串原样返回。"""
        assert _safe_str("hello") == "hello"

    def test_returns_empty_for_none(self) -> None:
        """None 返回空字符串。"""
        assert _safe_str(None) == ""

    def test_strips_whitespace(self) -> None:
        """去除首尾空白。"""
        assert _safe_str("  hello  ") == "hello"

    def test_converts_non_string(self) -> None:
        """非字符串类型转换为字符串。"""
        assert _safe_str(123) == "123"
        assert _safe_str(45.6) == "45.6"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# _safe_float
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSafeFloat:
    """_safe_float — 安全浮点数转换。"""

    def test_returns_float_from_float(self) -> None:
        """浮点数原样返回。"""
        result = _safe_float(295.5)
        assert result == 295.5
        assert isinstance(result, float)

    def test_returns_float_from_int(self) -> None:
        """整数转换为浮点数。"""
        result = _safe_float(42)
        assert result == 42.0
        assert isinstance(result, float)

    def test_returns_float_from_string(self) -> None:
        """数值字符串转换为浮点数。"""
        assert _safe_float("295.5") == 295.5

    def test_returns_none_for_none(self) -> None:
        """None 返回 None。"""
        assert _safe_float(None) is None

    def test_returns_none_for_non_numeric_string(self) -> None:
        """非数值字符串返回 None。"""
        assert _safe_float("N/A") is None
        assert _safe_float("hello") is None
        assert _safe_float("") is None

    def test_handles_zero(self) -> None:
        """0 正确返回。"""
        assert _safe_float(0) == 0.0
        assert _safe_float("0") == 0.0

    def test_handles_negative(self) -> None:
        """负值正确返回。"""
        assert _safe_float(-100.5) == -100.5
        assert _safe_float("-100.5") == -100.5


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# _safe_int
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSafeInt:
    """_safe_int — 安全整数转换。"""

    def test_returns_int_from_int(self) -> None:
        """整数原样返回。"""
        assert _safe_int(42) == 42

    def test_returns_int_from_string(self) -> None:
        """数值字符串转换为整数。"""
        assert _safe_int("123") == 123

    def test_returns_zero_for_float_string(self) -> None:
        """浮点数字符串无法直接 int() 转换，返回 0。"""
        assert _safe_int("123.9") == 0

    def test_returns_zero_for_none(self) -> None:
        """None 返回 0。"""
        assert _safe_int(None) == 0

    def test_returns_zero_for_non_numeric(self) -> None:
        """非数值字符串返回 0。"""
        assert _safe_int("N/A") == 0
        assert _safe_int("hello") == 0

    def test_returns_zero_for_empty_string(self) -> None:
        """空字符串返回 0。"""
        assert _safe_int("") == 0


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DDL 表结构验证
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestMarsDDL:
    """MARS 表 DDL 验证 —— 4 张表的结构正确性。"""

    def test_create_boxed_beef_table(self) -> None:
        """mars_boxed_beef 表包含所有必需列。"""
        c = sqlite3.connect(":memory:")
        c.execute(_MARS_BOXED_BEEF_DDL)
        cur = c.execute("PRAGMA table_info(mars_boxed_beef)")
        columns = {row[1]: row[2] for row in cur.fetchall()}
        assert "report_date" in columns
        assert "cutout_name" in columns
        assert "price_dollars_per_cwt" in columns
        assert "load_count" in columns
        assert "change_prev_day" in columns
        c.close()

    def test_create_feeder_cattle_table(self) -> None:
        """mars_feeder_cattle 表包含所有必需列。"""
        c = sqlite3.connect(":memory:")
        c.execute(_MARS_FEEDER_CATTLE_DDL)
        cur = c.execute("PRAGMA table_info(mars_feeder_cattle)")
        columns = {row[1]: row[2] for row in cur.fetchall()}
        assert "report_date" in columns
        assert "state" in columns
        assert "weight_class" in columns
        assert "price_dollars_per_cwt" in columns
        assert "head_count" in columns
        c.close()

    def test_create_weekly_slaughter_table(self) -> None:
        """mars_weekly_slaughter 表包含所有必需列。"""
        c = sqlite3.connect(":memory:")
        c.execute(_MARS_WEEKLY_SLAUGHTER_DDL)
        cur = c.execute("PRAGMA table_info(mars_weekly_slaughter)")
        columns = {row[1]: row[2] for row in cur.fetchall()}
        assert "report_date" in columns
        assert "species" in columns
        assert "category" in columns
        assert "head_count" in columns
        c.close()

    def test_create_feedlot_cost_table(self) -> None:
        """mars_feedlot_cost 表包含所有必需列。"""
        c = sqlite3.connect(":memory:")
        c.execute(_MARS_FEEDLOT_COST_DDL)
        cur = c.execute("PRAGMA table_info(mars_feedlot_cost)")
        columns = {row[1]: row[2] for row in cur.fetchall()}
        assert "report_date" in columns
        assert "cost_type" in columns
        assert "cost_category" in columns
        assert "cost_dollars_per_head" in columns
        assert "cost_dollars_per_cwt" in columns
        c.close()

    def test_create_all_4_tables(self) -> None:
        """4 张表同时创建成功。"""
        c = sqlite3.connect(":memory:")
        c.execute(_MARS_BOXED_BEEF_DDL)
        c.execute(_MARS_FEEDER_CATTLE_DDL)
        c.execute(_MARS_WEEKLY_SLAUGHTER_DDL)
        c.execute(_MARS_FEEDLOT_COST_DDL)
        cur = c.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cur.fetchall()}
        assert "mars_boxed_beef" in tables
        assert "mars_feeder_cattle" in tables
        assert "mars_weekly_slaughter" in tables
        assert "mars_feedlot_cost" in tables
        c.close()

    def test_ddl_is_idempotent(self) -> None:
        """DDL 可重复执行（IF NOT EXISTS）。"""
        c = sqlite3.connect(":memory:")
        c.execute(_MARS_BOXED_BEEF_DDL)
        c.execute(_MARS_BOXED_BEEF_DDL)  # 不应报错
        c.execute(_MARS_BOXED_BEEF_DDL)  # 第三次
        cur = c.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cur.fetchall()]
        assert "mars_boxed_beef" in tables
        c.close()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# _insert_by_table — 表名路由
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestInsertByTable:
    """_insert_by_table — 按表名路由到正确的插入函数。"""

    def test_routes_to_boxed_beef(self, conn: sqlite3.Connection) -> None:
        """mars_boxed_beef 路由到 _insert_boxed_beef。"""
        item: dict[str, Any] = {
            "report_date": "2024-01-15",
            "cutout_name": "Choice",
            "price_dollars_per_cwt": 295.5,
        }
        _insert_by_table(conn, item, "mars_boxed_beef", "ams_2454", "LM_XB459")
        conn.commit()
        cur = conn.execute("SELECT COUNT(*) FROM mars_boxed_beef")
        assert cur.fetchone()[0] == 1

    def test_routes_to_feeder_cattle(self, conn: sqlite3.Connection) -> None:
        """mars_feeder_cattle 路由到 _insert_feeder_cattle。"""
        item: dict[str, Any] = {
            "report_date": "2024-01-15",
            "weight_class": "600-650 lbs",
            "price_dollars_per_cwt": 250.0,
        }
        _insert_by_table(conn, item, "mars_feeder_cattle", "ams_2907", "LM_XB460")
        conn.commit()
        cur = conn.execute("SELECT COUNT(*) FROM mars_feeder_cattle")
        assert cur.fetchone()[0] == 1

    def test_routes_to_weekly_slaughter(self, conn: sqlite3.Connection) -> None:
        """mars_weekly_slaughter 路由到 _insert_weekly_slaughter。"""
        item: dict[str, Any] = {
            "report_date": "2024-01-15",
            "category": "Steers",
            "head_count": 500000,
        }
        _insert_by_table(conn, item, "mars_weekly_slaughter", "ams_2449", "LM_XB461")
        conn.commit()
        cur = conn.execute("SELECT COUNT(*) FROM mars_weekly_slaughter")
        assert cur.fetchone()[0] == 1

    def test_routes_to_feedlot_cost(self, conn: sqlite3.Connection) -> None:
        """mars_feedlot_cost 路由到 _insert_feedlot_cost。"""
        item: dict[str, Any] = {
            "report_date": "2024-01-15",
            "cost_type": "TX/OK/NM Steers",
            "cost_dollars_per_cwt": 185.0,
        }
        _insert_by_table(conn, item, "mars_feedlot_cost", "ams_2494", "LM_XB462")
        conn.commit()
        cur = conn.execute("SELECT COUNT(*) FROM mars_feedlot_cost")
        assert cur.fetchone()[0] == 1

    def test_unknown_table_logs_warning(self, conn: sqlite3.Connection, caplog) -> None:
        """未知表名不会崩溃，仅记录警告。"""
        import logging

        caplog.set_level(logging.WARNING)
        item: dict[str, Any] = {"report_date": "2024-01-15"}
        _insert_by_table(conn, item, "unknown_table", "slug_1", "slug_name_1")
        # 不应抛出异常


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# _insert_boxed_beef
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestInsertBoxedBeef:
    """_insert_boxed_beef — Boxed Beef Cutout 数据插入。"""

    def test_inserts_valid_record(self, conn: sqlite3.Connection) -> None:
        """正常记录插入成功。"""
        item: dict[str, Any] = {
            "report_date": "2024-01-15",
            "cutout_name": "Choice",
            "cutout_type": "1-3 600-900 lbs",
            "price_type": "cutout_value",
            "price_dollars_per_cwt": 295.5,
            "load_count": 120,
            "change_prev_day": 1.5,
            "change_week_ago": -2.0,
            "change_year_ago": 15.0,
        }
        _insert_boxed_beef(conn, item, "ams_2454", "LM_XB459")
        conn.commit()
        cur = conn.execute("SELECT * FROM mars_boxed_beef WHERE cutout_name='Choice'")
        row = cur.fetchone()
        assert row is not None
        # price_dollars_per_cwt is column index 9
        col_names = [desc[0] for desc in cur.description]
        idx = col_names.index("price_dollars_per_cwt")
        assert row[idx] == 295.5

    def test_skips_duplicate_on_unique_constraint(self, conn: sqlite3.Connection) -> None:
        """UNIQUE(report_date, cutout_name, price_type) 重复时跳过（INSERT OR IGNORE）。"""
        item: dict[str, Any] = {
            "report_date": "2024-01-15",
            "cutout_name": "Choice",
            "price_dollars_per_cwt": 295.5,
        }
        _insert_boxed_beef(conn, item, "ams_2454", "LM_XB459")
        _insert_boxed_beef(conn, item, "ams_2454", "LM_XB459")  # 重复
        conn.commit()
        cur = conn.execute("SELECT COUNT(*) FROM mars_boxed_beef")
        assert cur.fetchone()[0] == 1

    def test_missing_report_date_raises(self, conn: sqlite3.Connection) -> None:
        """缺少 report_date 抛出 ValueError。"""
        item: dict[str, Any] = {"cutout_name": "Choice"}
        with pytest.raises(ValueError, match="Missing required fields"):
            _insert_boxed_beef(conn, item, "ams_2454", "LM_XB459")

    def test_missing_cutout_name_raises(self, conn: sqlite3.Connection) -> None:
        """缺少 cutout_name 抛出 ValueError。"""
        item: dict[str, Any] = {"report_date": "2024-01-15"}
        with pytest.raises(ValueError, match="Missing required fields"):
            _insert_boxed_beef(conn, item, "ams_2454", "LM_XB459")

    def test_handles_none_prices(self, conn: sqlite3.Connection) -> None:
        """价格字段为 None 时正常插入（NULL）。"""
        item: dict[str, Any] = {
            "report_date": "2024-01-15",
            "cutout_name": "Select",
            "price_dollars_per_cwt": None,
        }
        _insert_boxed_beef(conn, item, "ams_2454", "LM_XB459")
        conn.commit()
        cur = conn.execute(
            "SELECT price_dollars_per_cwt FROM mars_boxed_beef WHERE cutout_name='Select'"
        )
        assert cur.fetchone()[0] is None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# _insert_feeder_cattle
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestInsertFeederCattle:
    """_insert_feeder_cattle — Feeder Cattle 数据插入。"""

    def test_inserts_valid_record(self, conn: sqlite3.Connection) -> None:
        """正常记录插入成功。"""
        item: dict[str, Any] = {
            "report_date": "2024-01-15",
            "state": "OK",
            "weight_class": "600-650 lbs",
            "price_type": "weighted_avg",
            "price_dollars_per_cwt": 250.0,
            "head_count": 5000,
        }
        _insert_feeder_cattle(conn, item, "ams_2907", "LM_XB460")
        conn.commit()
        cur = conn.execute("SELECT COUNT(*) FROM mars_feeder_cattle")
        assert cur.fetchone()[0] == 1

    def test_defaults_missing_state_to_empty(self, conn: sqlite3.Connection) -> None:
        """缺少 state 时默认为空字符串。"""
        item: dict[str, Any] = {
            "report_date": "2024-01-15",
            "weight_class": "500-550 lbs",
        }
        _insert_feeder_cattle(conn, item, "ams_2907", "LM_XB460")
        conn.commit()
        cur = conn.execute(
            "SELECT state FROM mars_feeder_cattle WHERE weight_class='500-550 lbs'"
        )
        assert cur.fetchone()[0] == ""


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# _insert_weekly_slaughter
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestInsertWeeklySlaughter:
    """_insert_weekly_slaughter — 周度屠宰数据插入。"""

    def test_inserts_valid_record(self, conn: sqlite3.Connection) -> None:
        """正常记录插入成功。"""
        item: dict[str, Any] = {
            "report_date": "2024-01-15",
            "species": "Cattle",
            "category": "Steers",
            "head_count": 500000,
            "change_prev_week": 5000,
            "change_prev_year": -10000,
        }
        _insert_weekly_slaughter(conn, item, "ams_2449", "LM_XB461")
        conn.commit()
        cur = conn.execute("SELECT COUNT(*) FROM mars_weekly_slaughter")
        assert cur.fetchone()[0] == 1


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# _insert_feedlot_cost
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestInsertFeedlotCost:
    """_insert_feedlot_cost — 育肥成本数据插入。"""

    def test_inserts_valid_record(self, conn: sqlite3.Connection) -> None:
        """正常记录插入成功。"""
        item: dict[str, Any] = {
            "report_date": "2024-01-15",
            "cost_type": "TX/OK/NM Steers",
            "cost_category": "Live Cattle Input",
            "cost_dollars_per_head": None,
            "cost_dollars_per_cwt": 185.0,
        }
        _insert_feedlot_cost(conn, item, "ams_2494", "LM_XB462")
        conn.commit()
        cur = conn.execute("SELECT COUNT(*) FROM mars_feedlot_cost")
        assert cur.fetchone()[0] == 1
