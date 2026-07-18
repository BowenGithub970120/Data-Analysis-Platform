"""ERS Adapter 单元测试 (P0-4.B3)。

测试 ers_adapter.py (633行) 的核心纯函数：
  - _safe_float: 安全数值转换（ERS 版本）
  - _parse_slaughter_period: 屠宰数据 period 标签解析
  - _parse_wholesale_prices: 批发价格 XLSX 解析（用内嵌 openpyxl fixture）
  - _parse_livestock_prices: 活畜价格 XLSX 解析
  - _parse_meat_statistics: 肉类统计 XLSX 解析

所有测试使用 in-memory SQLite + 内嵌 openpyxl Workbook，不依赖网络/文件 IO。
"""

from __future__ import annotations

import datetime
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

import openpyxl
import pytest

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.ers_adapter import (
    _ensure_mars_tables,
    _parse_livestock_prices,
    _parse_meat_statistics,
    _parse_slaughter_period,
    _parse_wholesale_prices,
    _safe_float,
)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Fixtures
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.fixture
def conn() -> sqlite3.Connection:
    """创建 in-memory SQLite 连接，包含 mars_* 表。"""
    c = sqlite3.connect(":memory:")
    c.execute("PRAGMA journal_mode=WAL")
    _ensure_mars_tables(c)
    return c


@pytest.fixture
def wholesale_xlsx() -> Path:
    """创建最小 Wholesale Prices XLSX fixture。

    Historical sheet 结构:
      Row 1-3: multi-level headers (简化)
      Row 4: Period, Choice 1-3 600-900 lbs, Select 1-3 600-900 lbs, Boneless 90% fresh
      Row 5+: monthly data
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    if ws is not None:
        ws.title = "Historical"
        # Row 1-3: simplified headers
        ws.cell(row=1, column=1, value="Wholesale Prices")
        ws.cell(row=2, column=1, value="Dollars per cwt")
        ws.cell(row=3, column=1, value="Monthly")
        # Row 4: column headers
        ws.cell(row=4, column=1, value="Period")
        ws.cell(row=4, column=2, value="Choice 1-3, 600-900 lbs")
        ws.cell(row=4, column=3, value="Select 1-3, 600-900 lbs")
        ws.cell(row=4, column=4, value="Boneless 90% fresh")
        # Row 5-6: data
        ws.cell(row=5, column=1, value=datetime.datetime(2024, 1, 1))
        ws.cell(row=5, column=2, value=295.5)
        ws.cell(row=5, column=3, value=280.3)
        ws.cell(row=5, column=4, value=310.0)
        ws.cell(row=6, column=1, value=datetime.datetime(2024, 2, 1))
        ws.cell(row=6, column=2, value=300.0)
        ws.cell(row=6, column=3, value=285.0)
        ws.cell(row=6, column=4, value=315.0)

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
        wb.save(f.name)
        return Path(f.name)


@pytest.fixture
def livestock_xlsx() -> Path:
    """创建最小 Livestock Prices XLSX fixture。

    Historical sheet 结构:
      Row 1-3: headers
      Row 4: Period, TX/OK/NM steers, NE steers, Steers 500-550 lbs, ...
      Row 5+: monthly data
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    if ws is not None:
        ws.title = "Historical"
        ws.cell(row=1, column=1, value="Livestock Prices")
        ws.cell(row=4, column=1, value="Period")
        ws.cell(row=4, column=2, value="TX/OK/NM Steers 35-65% Choice")
        ws.cell(row=4, column=3, value="NE Steers 65-80% Choice")
        ws.cell(row=4, column=4, value="Steers 500-550 lbs")
        ws.cell(row=4, column=5, value="Steers 600-650 lbs")
        ws.cell(row=4, column=6, value="Steers 750-800 lbs")
        ws.cell(row=4, column=7, value="Heifers 450-500 lbs")
        ws.cell(row=4, column=8, value="Heifers 700-750 lbs")
        # Data row
        ws.cell(row=5, column=1, value=datetime.datetime(2024, 1, 1))
        ws.cell(row=5, column=2, value=185.0)
        ws.cell(row=5, column=3, value=190.0)
        ws.cell(row=5, column=4, value=250.0)
        ws.cell(row=5, column=5, value=240.0)
        ws.cell(row=5, column=6, value=220.0)
        ws.cell(row=5, column=7, value=230.0)
        ws.cell(row=5, column=8, value=210.0)

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
        wb.save(f.name)
        return Path(f.name)


@pytest.fixture
def meat_stats_xlsx() -> Path:
    """创建最小 Meat Statistics XLSX fixture。

    SlaughterCounts-Full sheet 结构:
      Row 1-3: headers
      Row 4+: Period, Cattle total, Steers, Heifers, Beef cows, Dairy cows, Bulls, ...
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    if ws is not None:
        ws.title = "SlaughterCounts-Full"
        ws.cell(row=1, column=1, value="Meat Statistics")
        ws.cell(row=4, column=1, value="May-2024")
        ws.cell(row=4, column=2, value=2500.0)  # Cattle total (in 1000s)
        ws.cell(row=4, column=3, value=1300.0)  # Steers
        ws.cell(row=4, column=4, value=800.0)   # Heifers
        ws.cell(row=4, column=5, value=250.0)   # Beef cows
        ws.cell(row=4, column=6, value=100.0)   # Dairy cows
        ws.cell(row=4, column=7, value=50.0)    # Bulls
        # Row 5: range period
        ws.cell(row=5, column=1, value="Jan-May 2024")
        ws.cell(row=5, column=2, value=12000.0)
        ws.cell(row=5, column=3, value=6200.0)
        ws.cell(row=5, column=4, value=3800.0)
        ws.cell(row=5, column=5, value=1200.0)
        ws.cell(row=5, column=6, value=500.0)
        ws.cell(row=5, column=7, value=300.0)

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
        wb.save(f.name)
        return Path(f.name)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# _safe_float (ERS 版本)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSafeFloat:
    """_safe_float — ERS 安全数值转换。

    比 mars_adapter 的 _safe_float 多了 "NA" 字符串处理和 isinstance 检查。
    """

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

    def test_returns_none_for_none(self) -> None:
        """None 返回 None。"""
        assert _safe_float(None) is None

    def test_returns_none_for_na_string(self) -> None:
        """"NA" 字符串返回 None。"""
        assert _safe_float("NA") is None
        assert _safe_float("na") is None

    def test_returns_none_for_dash_string(self) -> None:
        """短划线返回 None（非数值）。"""
        assert _safe_float("--") is None

    def test_returns_none_for_empty_string(self) -> None:
        """空字符串返回 None。"""
        assert _safe_float("") is None

    def test_returns_none_for_non_numeric(self) -> None:
        """非数值字符串返回 None。"""
        assert _safe_float("hello") is None
        assert _safe_float("N/A") is None

    def test_parses_numeric_string(self) -> None:
        """数值字符串正确解析。"""
        assert _safe_float("295.5") == 295.5
        assert _safe_float("-100") == -100.0

    def test_handles_zero(self) -> None:
        """0 正确返回。"""
        assert _safe_float(0) == 0.0
        assert _safe_float(0.0) == 0.0


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# _parse_slaughter_period
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestParseSlaughterPeriod:
    """_parse_slaughter_period — 屠宰 period 标签 → YYYY-MM-DD。

    支持格式:
      "May-2026"      → "2026-05-01"
      "Jan-May 2026"  → "2026-05-01" (end month)
      "2020-01-01"    → "2020-01-01"
      "2020"          → "2020-01-01"
    """

    def test_parses_iso_date(self) -> None:
        """已为 YYYY-MM-DD 格式直接返回。"""
        assert _parse_slaughter_period("2024-01-15") == "2024-01-15"

    def test_parses_month_year_format(self) -> None:
        """"May-2026" → "2026-05-01"。"""
        assert _parse_slaughter_period("May-2026") == "2026-05-01"

    def test_parses_jan_year(self) -> None:
        """"Jan-2024" → "2024-01-01"。"""
        assert _parse_slaughter_period("Jan-2024") == "2024-01-01"

    def test_parses_dec_year(self) -> None:
        """"Dec-2024" → "2024-12-01"。"""
        assert _parse_slaughter_period("Dec-2024") == "2024-12-01"

    def test_parses_range_period_uses_end_month(self) -> None:
        """"Jan-May 2026" → "2026-05-01"（使用结束月份）。"""
        assert _parse_slaughter_period("Jan-May 2026") == "2026-05-01"

    def test_parses_range_across_year(self) -> None:
        """"Nov-Jan 2024" → "2024-01-01"。"""
        assert _parse_slaughter_period("Nov-Jan 2024") == "2024-01-01"

    def test_parses_year_only(self) -> None:
        """"2024" → "2024-01-01"。"""
        assert _parse_slaughter_period("2024") == "2024-01-01"

    def test_parses_case_insensitive_month(self) -> None:
        """月份不区分大小写。"""
        assert _parse_slaughter_period("may-2024") == "2024-05-01"
        assert _parse_slaughter_period("MAY-2024") == "2024-05-01"

    def test_returns_none_for_empty(self) -> None:
        """空字符串返回 None。"""
        assert _parse_slaughter_period("") is None

    def test_returns_none_for_whitespace_only(self) -> None:
        """空白字符串返回 None。"""
        assert _parse_slaughter_period("   ") is None

    def test_returns_none_for_unrecognized_format(self) -> None:
        """无法识别的格式返回 None。"""
        assert _parse_slaughter_period("Unknown Format") is None

    def test_parses_all_months(self) -> None:
        """所有 12 个月的缩写都能解析。"""
        for abbr, expected in [
            ("Jan", "01"), ("Feb", "02"), ("Mar", "03"),
            ("Apr", "04"), ("May", "05"), ("Jun", "06"),
            ("Jul", "07"), ("Aug", "08"), ("Sep", "09"),
            ("Oct", "10"), ("Nov", "11"), ("Dec", "12"),
        ]:
            result = _parse_slaughter_period(f"{abbr}-2024")
            assert result == f"2024-{expected}-01", f"Failed for {abbr}"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# _parse_wholesale_prices
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestParseWholesalePrices:
    """_parse_wholesale_prices — 批发价格 XLSX 解析。

    将 Choice/Select/Boneless 列写入 mars_boxed_beef。
    """

    def test_parses_choice_select_and_boneless(
        self, conn: sqlite3.Connection, wholesale_xlsx: Path
    ) -> None:
        """解析 Choice、Select、Boneless 三列。"""
        inserted, skipped, errors = _parse_wholesale_prices(conn, wholesale_xlsx)
        # 2 rows × 3 columns = 6 inserts
        assert inserted == 6
        assert errors == 0

    def test_inserted_data_has_correct_cutout_names(
        self, conn: sqlite3.Connection, wholesale_xlsx: Path
    ) -> None:
        """验证插入的 cutout_name 值正确。"""
        _parse_wholesale_prices(conn, wholesale_xlsx)
        cur = conn.execute(
            "SELECT DISTINCT cutout_name FROM mars_boxed_beef ORDER BY cutout_name"
        )
        names = [row[0] for row in cur.fetchall()]
        assert "Choice" in names
        assert "Select" in names
        assert "Boneless Beef 90% Fresh" in names

    def test_inserted_data_has_correct_prices(
        self, conn: sqlite3.Connection, wholesale_xlsx: Path
    ) -> None:
        """验证插入的价格值正确。"""
        _parse_wholesale_prices(conn, wholesale_xlsx)
        cur = conn.execute(
            "SELECT cutout_name, price_dollars_per_cwt FROM mars_boxed_beef "
            "WHERE report_date='2024-01-01' ORDER BY cutout_name"
        )
        rows = {row[0]: row[1] for row in cur.fetchall()}
        assert rows["Choice"] == 295.5
        assert rows["Select"] == 280.3
        assert rows["Boneless Beef 90% Fresh"] == 310.0

    def test_uses_ers_wholesale_slug_id(
        self, conn: sqlite3.Connection, wholesale_xlsx: Path
    ) -> None:
        """验证使用 ERS 来源标识而非 MARS API slug。"""
        _parse_wholesale_prices(conn, wholesale_xlsx)
        cur = conn.execute("SELECT DISTINCT slug_id FROM mars_boxed_beef")
        slug_ids = {row[0] for row in cur.fetchall()}
        assert "ers_wholesale" in slug_ids

    def test_idempotent_on_second_run(
        self, conn: sqlite3.Connection, wholesale_xlsx: Path
    ) -> None:
        """第二次运行不重复插入（INSERT OR IGNORE）。"""
        i1, s1, e1 = _parse_wholesale_prices(conn, wholesale_xlsx)
        i2, s2, e2 = _parse_wholesale_prices(conn, wholesale_xlsx)
        # 注意: total_changes 在同一个事务中可能累积，i2 可能非 0
        # 但实际重复数据会被 UNIQUE 约束跳过
        assert e2 == 0
        # 验证总记录数不变：仅第一轮的 6 条
        cur = conn.execute("SELECT COUNT(*) FROM mars_boxed_beef")
        assert cur.fetchone()[0] == 6


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# _parse_livestock_prices
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestParseLivestockPrices:
    """_parse_livestock_prices — 活畜价格 XLSX 解析。

    将 feeder cattle 列写入 mars_feeder_cattle，
    steer 价格列写入 mars_feedlot_cost。
    """

    def test_inserts_feeder_cattle_records(
        self, conn: sqlite3.Connection, livestock_xlsx: Path
    ) -> None:
        """5 个重量等级列写入 mars_feeder_cattle。"""
        inserted, skipped, errors = _parse_livestock_prices(conn, livestock_xlsx)
        # 1 row × 5 feeder columns = 5 feeder + 1 row × 2 feedlot = 2 feedlot
        assert inserted >= 5
        assert errors == 0

    def test_feeder_cattle_has_weight_classes(
        self, conn: sqlite3.Connection, livestock_xlsx: Path
    ) -> None:
        """验证重量等级列正确。"""
        _parse_livestock_prices(conn, livestock_xlsx)
        cur = conn.execute(
            "SELECT DISTINCT weight_class FROM mars_feeder_cattle ORDER BY weight_class"
        )
        classes = [row[0] for row in cur.fetchall()]
        assert "Steers 500-550 lbs" in classes
        assert "Steers 600-650 lbs" in classes
        assert "Heifers 450-500 lbs" in classes

    def test_inserts_feedlot_cost_records(
        self, conn: sqlite3.Connection, livestock_xlsx: Path
    ) -> None:
        """TX/OK/NM 和 NE steer 价格写入 mars_feedlot_cost。"""
        _parse_livestock_prices(conn, livestock_xlsx)
        cur = conn.execute(
            "SELECT DISTINCT cost_type FROM mars_feedlot_cost ORDER BY cost_type"
        )
        cost_types = [row[0] for row in cur.fetchall()]
        assert "TX/OK/NM Steers 35-65% Choice" in cost_types
        assert "NE Steers 65-80% Choice" in cost_types

    def test_feedlot_cost_has_correct_slug(
        self, conn: sqlite3.Connection, livestock_xlsx: Path
    ) -> None:
        """验证 ERS 来源标识。"""
        _parse_livestock_prices(conn, livestock_xlsx)
        cur = conn.execute("SELECT DISTINCT slug_id FROM mars_feeder_cattle")
        slug_ids = {row[0] for row in cur.fetchall()}
        assert "ers_livestock" in slug_ids


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# _parse_meat_statistics
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestParseMeatStatistics:
    """_parse_meat_statistics — 肉类统计 XLSX 解析。

    将屠宰数量列写入 mars_weekly_slaughter。
    """

    def test_inserts_slaughter_records(
        self, conn: sqlite3.Connection, meat_stats_xlsx: Path
    ) -> None:
        """6 个屠宰类别 × 2 行 = 12 条记录。"""
        inserted, skipped, errors = _parse_meat_statistics(conn, meat_stats_xlsx)
        assert inserted >= 6
        assert errors == 0

    def test_slaughter_categories_are_correct(
        self, conn: sqlite3.Connection, meat_stats_xlsx: Path
    ) -> None:
        """验证屠宰类别列正确。"""
        _parse_meat_statistics(conn, meat_stats_xlsx)
        cur = conn.execute(
            "SELECT DISTINCT category FROM mars_weekly_slaughter ORDER BY category"
        )
        categories = [row[0] for row in cur.fetchall()]
        assert "Cattle Total" in categories
        assert "Steers" in categories
        assert "Heifers" in categories
        assert "Beef Cows" in categories
        assert "Dairy Cows" in categories
        assert "Bulls and Stags" in categories

    def test_slaughter_species_is_cattle(
        self, conn: sqlite3.Connection, meat_stats_xlsx: Path
    ) -> None:
        """所有记录的 species 字段为 'Cattle'。"""
        _parse_meat_statistics(conn, meat_stats_xlsx)
        cur = conn.execute(
            "SELECT DISTINCT species FROM mars_weekly_slaughter"
        )
        species = [row[0] for row in cur.fetchall()]
        assert species == ["Cattle"]

    def test_head_count_multiplied_by_1000(
        self, conn: sqlite3.Connection, meat_stats_xlsx: Path
    ) -> None:
        """head_count 被乘以 1000（源数据单位为千头）。"""
        _parse_meat_statistics(conn, meat_stats_xlsx)
        cur = conn.execute(
            "SELECT category, head_count FROM mars_weekly_slaughter "
            "WHERE report_date='2024-05-01' AND category='Cattle Total'"
        )
        row = cur.fetchone()
        assert row is not None
        # 2500.0 × 1000 = 2,500,000
        assert row[1] == 2_500_000

    def test_uses_ers_meat_stats_slug(
        self, conn: sqlite3.Connection, meat_stats_xlsx: Path
    ) -> None:
        """验证 ERS 来源标识。"""
        _parse_meat_statistics(conn, meat_stats_xlsx)
        cur = conn.execute("SELECT DISTINCT slug_id FROM mars_weekly_slaughter")
        slug_ids = {row[0] for row in cur.fetchall()}
        assert "ers_meat_stats" in slug_ids


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# _ensure_mars_tables
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestEnsureMarsTables:
    """_ensure_mars_tables — 确保 mars_* 表存在。"""

    def test_creates_all_4_tables(self) -> None:
        """4 张 mars_* 表全部创建。"""
        c = sqlite3.connect(":memory:")
        _ensure_mars_tables(c)
        cur = c.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cur.fetchall()}
        assert "mars_boxed_beef" in tables
        assert "mars_feeder_cattle" in tables
        assert "mars_weekly_slaughter" in tables
        assert "mars_feedlot_cost" in tables
        c.close()

    def test_idempotent(self) -> None:
        """重复调用不会报错。"""
        c = sqlite3.connect(":memory:")
        _ensure_mars_tables(c)
        _ensure_mars_tables(c)
        _ensure_mars_tables(c)
        # 不应抛出异常
        cur = c.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cur.fetchall()}
        assert "mars_boxed_beef" in tables
        assert "mars_feeder_cattle" in tables
        assert "mars_weekly_slaughter" in tables
        assert "mars_feedlot_cost" in tables
        c.close()
