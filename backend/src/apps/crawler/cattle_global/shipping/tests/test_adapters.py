"""Shipping Adapter 单元测试。

测试 5 个 adapter 的 HTML 解析和 DB 写入逻辑：
- fetch_cicfi() — CICFI HTML 解析
- fetch_scfi()  — SCFI HTML 解析
- fetch_ccfi()  — CCFI HTML 解析
- fetch_bdi()   — BDI HTML 解析
- fetch_bdti()  — BDTI HTML 解析

所有测试使用 mock HTTP 响应（不真实发请求），
使用临时 SQLite 内存数据库验证写入结果。
"""

from __future__ import annotations

import sqlite3
from unittest.mock import AsyncMock, patch

import pytest

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 测试用 HTML fixture
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CICFI_HTML = """<!DOCTYPE html>
<html>
<head><title>CICFI - 中国进口集装箱运价指数</title></head>
<body>
<div class="index-table">
<table>
  <tr><th>航线</th><th>上期(2026-01-10)</th><th>本期(2026-01-17)</th><th>与上期比涨跌(%)</th></tr>
  <tr><td>南美→中国</td><td>1250.50</td><td>1268.30</td><td>1.42%</td></tr>
  <tr><td>澳新→中国</td><td>980.00</td><td>995.20</td><td>1.55%</td></tr>
  <tr><td>美西→中国</td><td>2100.75</td><td>2089.40</td><td>-0.54%</td></tr>
  <tr><td>美东→中国</td><td>3200.00</td><td>3225.60</td><td>0.80%</td></tr>
</table>
</div>
</body>
</html>"""

SCFI_HTML = """<!DOCTYPE html>
<html>
<head><title>SCFI - 上海出口集装箱运价指数</title></head>
<body>
<table>
  <tr><th>航线</th><th>单位</th><th>权重</th><th>上期(2026-01-10)</th><th>本期(2026-01-17)</th><th>与上期比涨跌</th></tr>
  <tr><td>综合指数</td><td>点</td><td>100%</td><td>2290.68</td><td>2310.50</td><td>19.82</td></tr>
  <tr><td>欧洲基本港</td><td>USD/TEU</td><td>20%</td><td>1450</td><td>1480</td><td>30</td></tr>
  <tr><td>地中海基本港</td><td>USD/TEU</td><td>10%</td><td>2350</td><td>2400</td><td>50</td></tr>
  <tr><td>美西基本港</td><td>USD/FEU</td><td>20%</td><td>3400</td><td>3350</td><td>-50</td></tr>
  <tr><td>美东基本港</td><td>USD/FEU</td><td>15%</td><td>4500</td><td>4550</td><td>50</td></tr>
  <tr><td>波斯湾基本港</td><td>USD/TEU</td><td>5%</td><td>1250</td><td>1260</td><td>10</td></tr>
  <tr><td>澳新基本港</td><td>USD/TEU</td><td>5%</td><td>1100</td><td>1120</td><td>20</td></tr>
  <tr><td>南非基本港</td><td>USD/TEU</td><td>2.5%</td><td>1550</td><td>1560</td><td>10</td></tr>
  <tr><td>南美基本港</td><td>USD/TEU</td><td>2.5%</td><td>2200</td><td>2180</td><td>-20</td></tr>
</table>
</body>
</html>"""

CCFI_HTML = """<!DOCTYPE html>
<html>
<head><title>CCFI - 中国出口集装箱运价指数</title></head>
<body>
<table>
  <tr><th>航线</th><th>上期(2026-01-10)</th><th>本期(2026-01-17)</th><th>与上期比涨跌(%)</th></tr>
  <tr><td>运价综合指数</td><td>1500.50</td><td>1515.30</td><td>0.99%</td></tr>
  <tr><td>欧洲航线</td><td>2200.00</td><td>2210.00</td><td>0.45%</td></tr>
  <tr><td>地中海航线</td><td>2500.00</td><td>2520.00</td><td>0.80%</td></tr>
  <tr><td>美西航线</td><td>1800.00</td><td>1790.00</td><td>-0.56%</td></tr>
  <tr><td>美东航线</td><td>2800.00</td><td>2815.00</td><td>0.54%</td></tr>
  <tr><td>波斯湾/红海航线</td><td>1600.00</td><td>1610.00</td><td>0.63%</td></tr>
  <tr><td>澳新航线</td><td>1300.00</td><td>1315.00</td><td>1.15%</td></tr>
  <tr><td>南非航线</td><td>1200.00</td><td>1195.00</td><td>-0.42%</td></tr>
  <tr><td>南美航线</td><td>1900.00</td><td>1910.00</td><td>0.53%</td></tr>
  <tr><td>东西非航线</td><td>1400.00</td><td>1405.00</td><td>0.36%</td></tr>
  <tr><td>日本航线</td><td>800.00</td><td>805.00</td><td>0.63%</td></tr>
  <tr><td>东南亚航线</td><td>950.00</td><td>955.00</td><td>0.53%</td></tr>
  <tr><td>韩国航线</td><td>700.00</td><td>705.00</td><td>0.71%</td></tr>
</table>
</body>
</html>"""

BDI_HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<body>
<table>
  <tr><td>Date</td><td>Index</td><td>Change%</td></tr>
  <tr><td>2026/01/17</td><td>{price}</td><td>{change}</td></tr>
  <tr><td>2026/01/16</td><td>2700.00</td><td>-1.20%</td></tr>
  <tr><td>2026/01/15</td><td>2733.00</td><td>0.85%</td></tr>
</table>
</body>
</html>"""

BDTI_HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<body>
<table>
  <tr><td>Date</td><td>Index</td><td>Change%</td></tr>
  <tr><td>2026/01/17</td><td>{price}</td><td>{change}</td></tr>
  <tr><td>2026/01/16</td><td>950.00</td><td>-0.80%</td></tr>
  <tr><td>2026/01/15</td><td>958.00</td><td>1.10%</td></tr>
</table>
</body>
</html>"""


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 辅助函数
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _count_prices(conn: sqlite3.Connection) -> int:
    """返回 shipping_prices 表中的记录数。"""
    row = conn.execute("SELECT COUNT(*) FROM shipping_prices").fetchone()
    return row[0] if row else 0


def _get_price_by_route(conn: sqlite3.Connection, route_code: str) -> dict | None:
    """按 route_code 查询 shipping_prices 最新记录。"""
    row = conn.execute(
        """SELECT sp.index_value, sp.prev_value, sp.change_pct, sp.price_date
           FROM shipping_prices sp
           JOIN shipping_routes sr ON sr.id = sp.route_id
           WHERE sr.route_code = ?
           ORDER BY sp.price_date DESC
           LIMIT 1""",
        (route_code,),
    ).fetchone()
    if row is None:
        return None
    return {
        "index_value": row[0],
        "prev_value": row[1],
        "change_pct": row[2],
        "price_date": row[3],
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CICFI 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCicfiAdapter:
    """fetch_cicfi() —— CICFI 中国进口集装箱运价指数 HTML 解析。"""

    @pytest.mark.asyncio
    async def test_parse_cicfi_html_success(self, db_path: str) -> None:
        """mock HTTP 返回有效 HTML → 应解析 4 条航线并写入 DB。"""
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.text = CICFI_HTML

        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.cicfi_adapter.httpx.AsyncClient",
            autospec=True,
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value
            mock_client.get.return_value = mock_response

            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.cicfi_adapter import (
                fetch_cicfi,
            )

            result = await fetch_cicfi(db_path)

        assert result["inserted"] >= 1, f"Expected at least 1 inserted, got {result}"
        assert result["errors"] == 0, f"Expected 0 errors, got {result}"

        # 验证写入的记录结构
        conn = sqlite3.connect(db_path)
        try:
            count = _count_prices(conn)
            assert count >= 1

            # 验证南美航线
            # 注意：CICFI adapter 在正常解析路径中不提取 change_pct
            # （只在 index_value 为 None 的 fallback 路径中提取）
            sam = _get_price_by_route(conn, "CICFI_SAM")
            assert sam is not None, "CICFI_SAM should be inserted"
            assert sam["index_value"] == 1268.30
            assert sam["prev_value"] == 1250.50

            # 验证澳新航线
            aus = _get_price_by_route(conn, "CICFI_AUS")
            assert aus is not None, "CICFI_AUS should be inserted"
            assert aus["index_value"] == 995.20

        finally:
            conn.close()

    @pytest.mark.asyncio
    async def test_parse_cicfi_records_structure(self, db_path: str) -> None:
        """解析结果的每条记录应包含 route_code, price_date, index_value。"""
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.text = CICFI_HTML

        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.cicfi_adapter.httpx.AsyncClient",
            autospec=True,
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value
            mock_client.get.return_value = mock_response

            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.cicfi_adapter import (
                fetch_cicfi,
            )

            result = await fetch_cicfi(db_path)

        assert result["inserted"] >= 1

        conn = sqlite3.connect(db_path)
        try:
            rows = conn.execute(
                """SELECT sr.route_code, sp.price_date, sp.index_value, sp.prev_value, sp.change_pct
                   FROM shipping_prices sp
                   JOIN shipping_routes sr ON sr.id = sp.route_id
                   WHERE sr.route_code LIKE 'CICFI_%'
                   ORDER BY sr.route_code"""
            ).fetchall()

            for row in rows:
                route_code, price_date, index_value, prev_value, change_pct = row
                assert route_code.startswith("CICFI_"), f"Unexpected route_code: {route_code}"
                assert price_date is not None, f"price_date is None for {route_code}"
                assert isinstance(index_value, (int, float)), f"index_value type mismatch for {route_code}"
                assert index_value > 0, f"index_value should be positive for {route_code}"
        finally:
            conn.close()

    @pytest.mark.asyncio
    async def test_cicfi_http_failure_returns_error(self, db_path: str) -> None:
        """HTTP 请求全部失败 → 返回 errors=1。"""
        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.cicfi_adapter.httpx.AsyncClient",
            autospec=True,
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value
            import httpx

            mock_client.get.side_effect = httpx.RequestError("Connection refused")

            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.cicfi_adapter import (
                fetch_cicfi,
            )

            result = await fetch_cicfi(db_path)

        assert result["inserted"] == 0
        assert result["errors"] == 1


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SCFI 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestScfiAdapter:
    """fetch_scfi() —— SCFI 上海出口集装箱运价指数 HTML 解析。"""

    @pytest.mark.asyncio
    async def test_parse_scfi_html_success(self, db_path: str) -> None:
        """mock HTTP 返回有效 HTML → 应解析多条 SCFI 航线并写入 DB。"""
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.text = SCFI_HTML

        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.scfi_adapter.httpx.AsyncClient",
            autospec=True,
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value
            mock_client.get.return_value = mock_response

            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.scfi_adapter import fetch_scfi

            result = await fetch_scfi(db_path)

        assert result["inserted"] >= 1
        assert result["errors"] == 0

        conn = sqlite3.connect(db_path)
        try:
            count = _count_prices(conn)
            assert count >= 1

            # 验证综合指数
            comp = _get_price_by_route(conn, "SCFI_COMP")
            assert comp is not None, "SCFI_COMP should be inserted"
            assert comp["index_value"] == 2310.50
            assert comp["prev_value"] == 2290.68

            # 验证欧洲航线
            eur = _get_price_by_route(conn, "SCFI_EUR")
            assert eur is not None, "SCFI_EUR should be inserted"
            assert eur["index_value"] == 1480.0

        finally:
            conn.close()

    @pytest.mark.asyncio
    async def test_scfi_records_route_code_format(self, db_path: str) -> None:
        """所有 SCFI 记录的 route_code 应以 SCFI_ 开头。"""
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.text = SCFI_HTML

        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.scfi_adapter.httpx.AsyncClient",
            autospec=True,
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value
            mock_client.get.return_value = mock_response

            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.scfi_adapter import fetch_scfi

            await fetch_scfi(db_path)

        conn = sqlite3.connect(db_path)
        try:
            rows = conn.execute(
                """SELECT DISTINCT sr.route_code
                   FROM shipping_prices sp
                   JOIN shipping_routes sr ON sr.id = sp.route_id
                   WHERE sr.route_code LIKE 'SCFI_%'"""
            ).fetchall()

            assert len(rows) >= 1
            for (route_code,) in rows:
                assert route_code.startswith("SCFI_")
        finally:
            conn.close()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CCFI 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCcfiAdapter:
    """fetch_ccfi() —— CCFI 中国出口集装箱运价指数 HTML 解析。"""

    @pytest.mark.asyncio
    async def test_parse_ccfi_html_success(self, db_path: str) -> None:
        """mock HTTP 返回有效 HTML → 应解析 13 条 CCFI 航线并写入 DB。"""
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.text = CCFI_HTML

        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.ccfi_adapter.httpx.AsyncClient",
            autospec=True,
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value
            mock_client.get.return_value = mock_response

            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.ccfi_adapter import fetch_ccfi

            result = await fetch_ccfi(db_path)

        assert result["inserted"] >= 1
        assert result["errors"] == 0

        conn = sqlite3.connect(db_path)
        try:
            count = _count_prices(conn)
            assert count >= 1

            # 验证综合指数
            comp = _get_price_by_route(conn, "CCFI_COMP")
            assert comp is not None, "CCFI_COMP should be inserted"
            assert comp["index_value"] == 1515.30

            # 验证欧洲航线
            eur = _get_price_by_route(conn, "CCFI_EUR")
            assert eur is not None, "CCFI_EUR should be inserted"
            assert eur["index_value"] == 2210.00

        finally:
            conn.close()

    @pytest.mark.asyncio
    async def test_ccfi_count_matches_html_rows(self, db_path: str) -> None:
        """CCFI HTML 有 13 条航线 → 应全部插入。"""
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.text = CCFI_HTML

        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.ccfi_adapter.httpx.AsyncClient",
            autospec=True,
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value
            mock_client.get.return_value = mock_response

            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.ccfi_adapter import fetch_ccfi

            result = await fetch_ccfi(db_path)

        # HTML 中有 13 条航线数据行
        assert result["inserted"] == 13, f"Expected 13 inserted, got {result}"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# BDI 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestBdiAdapter:
    """fetch_bdi() —— BDI 波罗的海干散货运价指数 HTML 解析。"""

    @pytest.mark.asyncio
    async def test_parse_bdi_html_success(self, db_path: str) -> None:
        """mock HTTP 返回有效 stockq HTML → 应解析 BDI 系列指数。"""
        mock_response = AsyncMock()
        mock_response.status_code = 200

        # 为 5 个 URL 分别准备不同的 HTML
        url_to_html: dict[str, str] = {}
        for code in ["BDI_IDX", "BCI_IDX", "BPI_IDX", "BSI_IDX", "BHSI_IDX"]:
            url_to_html[f"https://www.stockq.org/index/{code[:3]}.php"] = BDI_HTML_TEMPLATE.format(
                price="2752.00",
                change="-3.10%",
            )

        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdi_adapter.httpx.AsyncClient",
            autospec=True,
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value

            async def _fake_get(url: str, headers=None, **kwargs):
                resp = AsyncMock()
                resp.status_code = 200
                resp.text = BDI_HTML_TEMPLATE.format(price="2752.00", change="-3.10%")
                return resp

            mock_client.get = AsyncMock(side_effect=_fake_get)

            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdi_adapter import fetch_bdi

            result = await fetch_bdi(db_path)

        assert result["inserted"] >= 1, f"Expected at least 1 inserted, got {result}"
        assert result["errors"] == 0, f"Expected 0 errors, got {result}"

        conn = sqlite3.connect(db_path)
        try:
            count = _count_prices(conn)
            assert count >= 1

            # 验证 BDI 指数
            bdi = _get_price_by_route(conn, "BDI_IDX")
            assert bdi is not None, "BDI_IDX should be inserted"
            assert bdi["index_value"] == 2752.00
            assert bdi["change_pct"] == -3.10

        finally:
            conn.close()

    @pytest.mark.asyncio
    async def test_bdi_records_have_price_date(self, db_path: str) -> None:
        """BDI 记录应包含有效的 price_date。"""
        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdi_adapter.httpx.AsyncClient",
            autospec=True,
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value

            async def _fake_get(url: str, headers=None, **kwargs):
                resp = AsyncMock()
                resp.status_code = 200
                resp.text = BDI_HTML_TEMPLATE.format(price="2752.00", change="-3.10%")
                return resp

            mock_client.get = AsyncMock(side_effect=_fake_get)

            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdi_adapter import fetch_bdi

            await fetch_bdi(db_path)

        conn = sqlite3.connect(db_path)
        try:
            rows = conn.execute(
                """SELECT sp.price_date FROM shipping_prices sp
                   JOIN shipping_routes sr ON sr.id = sp.route_id
                   WHERE sr.route_code IN ('BDI_IDX', 'BCI_IDX', 'BPI_IDX', 'BSI_IDX', 'BHSI_IDX')"""
            ).fetchall()

            for (price_date,) in rows:
                assert price_date is not None
                assert len(price_date) == 10, f"Expected YYYY-MM-DD format, got {price_date}"
        finally:
            conn.close()

    @pytest.mark.asyncio
    async def test_bdi_multiple_historical_records(self, db_path: str) -> None:
        """BDI stockq 页面含多行历史数据 → 应全部插入。"""
        multi_row_html = """<!DOCTYPE html>
<html>
<body>
<table>
  <tr><td>Date</td><td>Index</td><td>Change%</td></tr>
  <tr><td>2026/01/17</td><td>2752.00</td><td>-3.10%</td></tr>
  <tr><td>2026/01/16</td><td>2840.00</td><td>1.20%</td></tr>
  <tr><td>2026/01/15</td><td>2807.00</td><td>0.85%</td></tr>
  <tr><td>2026/01/14</td><td>2783.00</td><td>-0.42%</td></tr>
  <tr><td>2026/01/13</td><td>2795.00</td><td>1.50%</td></tr>
</table>
</body>
</html>"""

        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdi_adapter.httpx.AsyncClient",
            autospec=True,
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value

            async def _fake_get(url: str, headers=None, **kwargs):
                resp = AsyncMock()
                resp.status_code = 200
                resp.text = multi_row_html
                return resp

            mock_client.get = AsyncMock(side_effect=_fake_get)

            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdi_adapter import fetch_bdi

            result = await fetch_bdi(db_path)

        # 5 条指数 × 5 行历史数据 = 25 条
        assert result["inserted"] == 25, f"Expected 25 inserted (5 indices × 5 rows), got {result}"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# BDTI 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestBdtiAdapter:
    """fetch_bdti() —— BDTI 波罗的海油轮运价指数 HTML 解析。"""

    @pytest.mark.asyncio
    async def test_parse_bdti_html_success(self, db_path: str) -> None:
        """mock HTTP 返回有效 stockq HTML → 应解析 BDTI/BCTI 指数。"""
        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdti_adapter.httpx.AsyncClient",
            autospec=True,
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value

            async def _fake_get(url: str, headers=None, **kwargs):
                resp = AsyncMock()
                resp.status_code = 200
                resp.text = BDTI_HTML_TEMPLATE.format(price="980.00", change="-1.50%")
                return resp

            mock_client.get = AsyncMock(side_effect=_fake_get)

            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdti_adapter import fetch_bdti

            result = await fetch_bdti(db_path)

        assert result["inserted"] >= 1, f"Expected at least 1 inserted, got {result}"
        assert result["errors"] == 0, f"Expected 0 errors, got {result}"

        conn = sqlite3.connect(db_path)
        try:
            # 验证 BDTI
            bdti = _get_price_by_route(conn, "BDTI_IDX")
            assert bdti is not None, "BDTI_IDX should be inserted"
            assert bdti["index_value"] == 980.00
            assert bdti["change_pct"] == -1.50

            # 验证 BCTI
            bcti = _get_price_by_route(conn, "BCTI_IDX")
            assert bcti is not None, "BCTI_IDX should be inserted"
            assert bcti["index_value"] == 980.00

        finally:
            conn.close()

    @pytest.mark.asyncio
    async def test_bdti_handles_two_routes(self, db_path: str) -> None:
        """BDTI 应处理 BDTI_IDX 和 BCTI_IDX 两条航线。"""
        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdti_adapter.httpx.AsyncClient",
            autospec=True,
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value

            async def _fake_get(url: str, headers=None, **kwargs):
                resp = AsyncMock()
                resp.status_code = 200
                resp.text = BDTI_HTML_TEMPLATE.format(price="980.00", change="-1.50%")
                return resp

            mock_client.get = AsyncMock(side_effect=_fake_get)

            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdti_adapter import fetch_bdti

            await fetch_bdti(db_path)

        conn = sqlite3.connect(db_path)
        try:
            routes = conn.execute(
                """SELECT DISTINCT sr.route_code
                   FROM shipping_prices sp
                   JOIN shipping_routes sr ON sr.id = sp.route_id
                   WHERE sr.route_code IN ('BDTI_IDX', 'BCTI_IDX')"""
            ).fetchall()

            route_codes = {r[0] for r in routes}
            assert "BDTI_IDX" in route_codes
            assert "BCTI_IDX" in route_codes
        finally:
            conn.close()

    @pytest.mark.asyncio
    async def test_bdti_http_failure_on_all_urls(self, db_path: str) -> None:
        """所有 BDTI URL 请求失败 → 返回 errors 计数。"""
        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdti_adapter.httpx.AsyncClient",
            autospec=True,
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value

            async def _fake_get(url: str, headers=None, **kwargs):
                resp = AsyncMock()
                resp.status_code = 503
                return resp

            mock_client.get = AsyncMock(side_effect=_fake_get)

            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdti_adapter import fetch_bdti

            result = await fetch_bdti(db_path)

        assert result["errors"] >= 1, f"Expected errors >= 1, got {result}"
