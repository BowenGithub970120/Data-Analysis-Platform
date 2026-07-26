"""Shipping Collector 单元测试。

测试 6 个 Collector 的编排逻辑：
- 验证 source_name, source_type, _TABLES 设置正确
- 验证 _fetch_external() 正确委托给 adapter
- 验证 COLLECTOR_REGISTRY 注册完整性
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.orm import Session

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors import COLLECTOR_REGISTRY
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.bdi_collector import BdiCollector
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.bdti_collector import BdtiCollector
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.ccfi_collector import CcfiCollector
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.cicfi_collector import CicfiCollector
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.scfi_collector import ScfiCollector

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# COLLECTOR_REGISTRY 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCollectorRegistry:
    """COLLECTOR_REGISTRY 注册完整性验证。"""

    def test_all_6_shipping_collectors_registered(self) -> None:
        """所有 6 个 shipping 采集器应在 COLLECTOR_REGISTRY 中。"""
        expected = {"cicfi", "scfi", "ccfi", "bdi", "bdti", "wci"}
        registered = set(COLLECTOR_REGISTRY.keys())
        assert registered == expected, f"Expected {expected}, got {registered}"

    def test_all_collectors_subclass_base(self) -> None:
        """所有注册的 shipping 采集器应是 BaseCollector 的子类。"""
        for name in ["cicfi", "scfi", "ccfi", "bdi", "bdti", "wci"]:
            collector_cls = COLLECTOR_REGISTRY[name]
            assert issubclass(collector_cls, BaseCollector), (
                f"{name} collector is not a BaseCollector subclass"
            )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 各 Collector 配置测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCicfiCollectorConfig:
    """CicfiCollector 配置验证。"""

    def test_source_name(self, session: Session) -> None:
        collector = CicfiCollector(session)
        assert collector.source_name == "cicfi"

    def test_source_type(self, session: Session) -> None:
        collector = CicfiCollector(session)
        assert collector.source_type == DataSourceType.WEB_SCRAPE

    def test_tables(self, session: Session) -> None:
        collector = CicfiCollector(session)
        assert "shipping_prices" in collector._TABLES

    def test_incremental_column(self, session: Session) -> None:
        collector = CicfiCollector(session)
        assert collector._incremental_column == "price_date"


class TestScfiCollectorConfig:
    """ScfiCollector 配置验证。"""

    def test_source_name(self, session: Session) -> None:
        collector = ScfiCollector(session)
        assert collector.source_name == "scfi"

    def test_source_type(self, session: Session) -> None:
        collector = ScfiCollector(session)
        assert collector.source_type == DataSourceType.WEB_SCRAPE

    def test_tables(self, session: Session) -> None:
        collector = ScfiCollector(session)
        assert "shipping_prices" in collector._TABLES

    def test_incremental_column(self, session: Session) -> None:
        collector = ScfiCollector(session)
        assert collector._incremental_column == "price_date"


class TestCcfiCollectorConfig:
    """CcfiCollector 配置验证。"""

    def test_source_name(self, session: Session) -> None:
        collector = CcfiCollector(session)
        assert collector.source_name == "ccfi"

    def test_source_type(self, session: Session) -> None:
        collector = CcfiCollector(session)
        assert collector.source_type == DataSourceType.WEB_SCRAPE

    def test_tables(self, session: Session) -> None:
        collector = CcfiCollector(session)
        assert "shipping_prices" in collector._TABLES

    def test_incremental_column(self, session: Session) -> None:
        collector = CcfiCollector(session)
        assert collector._incremental_column == "price_date"


class TestBdiCollectorConfig:
    """BdiCollector 配置验证。"""

    def test_source_name(self, session: Session) -> None:
        collector = BdiCollector(session)
        assert collector.source_name == "bdi"

    def test_source_type(self, session: Session) -> None:
        collector = BdiCollector(session)
        assert collector.source_type == DataSourceType.WEB_SCRAPE

    def test_tables(self, session: Session) -> None:
        collector = BdiCollector(session)
        assert "shipping_prices" in collector._TABLES

    def test_incremental_column(self, session: Session) -> None:
        collector = BdiCollector(session)
        assert collector._incremental_column == "price_date"


class TestBdtiCollectorConfig:
    """BdtiCollector 配置验证。"""

    def test_source_name(self, session: Session) -> None:
        collector = BdtiCollector(session)
        assert collector.source_name == "bdti"

    def test_source_type(self, session: Session) -> None:
        collector = BdtiCollector(session)
        assert collector.source_type == DataSourceType.WEB_SCRAPE

    def test_tables(self, session: Session) -> None:
        collector = BdtiCollector(session)
        assert "shipping_prices" in collector._TABLES

    def test_incremental_column(self, session: Session) -> None:
        collector = BdtiCollector(session)
        assert collector._incremental_column == "price_date"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# _fetch_external 委托测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCicfiFetchExternal:
    """CicfiCollector._fetch_external() 委托给 cicfi_adapter.fetch_cicfi()。"""

    @pytest.mark.asyncio
    async def test_delegates_to_fetch_cicfi(self, session: Session) -> None:
        """_fetch_external() 应调用 fetch_cicfi() 并返回 FetchResult。"""
        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.cicfi_collector.settings",
        ) as mock_settings:
            mock_settings.DB_PATH_SHIPPING_FREIGHT = "/fake/path/shipping_freight.db"

            with patch(
                "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.cicfi_adapter.fetch_cicfi",
                new_callable=AsyncMock,
            ) as mock_fetch:
                mock_fetch.return_value = {"inserted": 4, "skipped": 0, "errors": 0}

                collector = CicfiCollector(session)
                result = await collector._fetch_external()

                mock_fetch.assert_called_once_with("/fake/path/shipping_freight.db")
                assert isinstance(result, FetchResult)
                assert result.source_name == "cicfi"
                assert result.table_name == "shipping_prices"
                assert result.rows_inserted == 4
                assert result.success is True

    @pytest.mark.asyncio
    async def test_fetch_external_handles_exception(self, session: Session) -> None:
        """adapter 抛出异常 → _fetch_external() 应捕获并返回失败 FetchResult。"""
        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.cicfi_collector.settings",
        ) as mock_settings:
            mock_settings.DB_PATH_SHIPPING_FREIGHT = "/fake/path/shipping_freight.db"

            with patch(
                "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.cicfi_adapter.fetch_cicfi",
                new_callable=AsyncMock,
            ) as mock_fetch:
                mock_fetch.side_effect = RuntimeError("Network timeout")

                collector = CicfiCollector(session)
                result = await collector._fetch_external()

                assert isinstance(result, FetchResult)
                assert result.success is False
                assert result.rows_errors == 1
                assert result.rows_inserted == 0


class TestScfiFetchExternal:
    """ScfiCollector._fetch_external() 委托给 scfi_adapter.fetch_scfi()。"""

    @pytest.mark.asyncio
    async def test_delegates_to_fetch_scfi(self, session: Session) -> None:
        """_fetch_external() 应调用 fetch_scfi() 并返回 FetchResult。"""
        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.scfi_collector.settings",
        ) as mock_settings:
            mock_settings.DB_PATH_SHIPPING_FREIGHT = "/fake/path/shipping_freight.db"

            with patch(
                "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.scfi_adapter.fetch_scfi",
                new_callable=AsyncMock,
            ) as mock_fetch:
                mock_fetch.return_value = {"inserted": 9, "skipped": 0, "errors": 0}

                collector = ScfiCollector(session)
                result = await collector._fetch_external()

                mock_fetch.assert_called_once_with("/fake/path/shipping_freight.db")
                assert result.source_name == "scfi"
                assert result.table_name == "shipping_prices"
                assert result.rows_inserted == 9
                assert result.success is True


class TestCcfiFetchExternal:
    """CcfiCollector._fetch_external() 委托给 ccfi_adapter.fetch_ccfi()。"""

    @pytest.mark.asyncio
    async def test_delegates_to_fetch_ccfi(self, session: Session) -> None:
        """_fetch_external() 应调用 fetch_ccfi() 并返回 FetchResult。"""
        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.ccfi_collector.settings",
        ) as mock_settings:
            mock_settings.DB_PATH_SHIPPING_FREIGHT = "/fake/path/shipping_freight.db"

            with patch(
                "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.ccfi_adapter.fetch_ccfi",
                new_callable=AsyncMock,
            ) as mock_fetch:
                mock_fetch.return_value = {"inserted": 13, "skipped": 0, "errors": 0}

                collector = CcfiCollector(session)
                result = await collector._fetch_external()

                mock_fetch.assert_called_once_with("/fake/path/shipping_freight.db")
                assert result.source_name == "ccfi"
                assert result.table_name == "shipping_prices"
                assert result.rows_inserted == 13
                assert result.success is True


class TestBdiFetchExternal:
    """BdiCollector._fetch_external() 委托给 bdi_adapter.fetch_bdi()。"""

    @pytest.mark.asyncio
    async def test_delegates_to_fetch_bdi(self, session: Session) -> None:
        """_fetch_external() 应调用 fetch_bdi() 并返回 FetchResult。"""
        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.bdi_collector.settings",
        ) as mock_settings:
            mock_settings.DB_PATH_SHIPPING_FREIGHT = "/fake/path/shipping_freight.db"

            with patch(
                "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdi_adapter.fetch_bdi",
                new_callable=AsyncMock,
            ) as mock_fetch:
                mock_fetch.return_value = {"inserted": 25, "skipped": 0, "errors": 0}

                collector = BdiCollector(session)
                result = await collector._fetch_external()

                mock_fetch.assert_called_once_with("/fake/path/shipping_freight.db")
                assert result.source_name == "bdi"
                assert result.table_name == "shipping_prices"
                assert result.rows_inserted == 25
                assert result.success is True


class TestBdtiFetchExternal:
    """BdtiCollector._fetch_external() 委托给 bdti_adapter.fetch_bdti()。"""

    @pytest.mark.asyncio
    async def test_delegates_to_fetch_bdti(self, session: Session) -> None:
        """_fetch_external() 应调用 fetch_bdti() 并返回 FetchResult。"""
        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.bdti_collector.settings",
        ) as mock_settings:
            mock_settings.DB_PATH_SHIPPING_FREIGHT = "/fake/path/shipping_freight.db"

            with patch(
                "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdti_adapter.fetch_bdti",
                new_callable=AsyncMock,
            ) as mock_fetch:
                mock_fetch.return_value = {"inserted": 6, "skipped": 0, "errors": 0}

                collector = BdtiCollector(session)
                result = await collector._fetch_external()

                mock_fetch.assert_called_once_with("/fake/path/shipping_freight.db")
                assert result.source_name == "bdti"
                assert result.table_name == "shipping_prices"
                assert result.rows_inserted == 6
                assert result.success is True


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 集成：Collector → Adapter 完整链路（mock HTTP）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCollectorAdapterIntegration:
    """Collector._fetch_external() → Adapter.fetch_xxx() 完整链路测试。"""

    @pytest.mark.asyncio
    async def test_cicfi_full_chain(self, session: Session) -> None:
        """CicfiCollector 通过 _fetch_external 触发完整采集链路。"""
        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.cicfi_collector.settings",
        ) as mock_settings:
            mock_settings.DB_PATH_SHIPPING_FREIGHT = "/fake/db.db"

            mock_result = {"inserted": 4, "skipped": 0, "errors": 0}
            with patch(
                "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.cicfi_adapter.fetch_cicfi",
                new_callable=AsyncMock,
                return_value=mock_result,
            ):
                collector = CicfiCollector(session)
                result = await collector._fetch_external()

                assert result.success is True
                assert result.rows_inserted == 4
                assert result.source_name == "cicfi"

    @pytest.mark.asyncio
    async def test_bdi_full_chain_with_errors(self, session: Session) -> None:
        """BdiCollector adapter 返回部分错误 → FetchResult 应反映。"""
        with patch(
            "backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.bdi_collector.settings",
        ) as mock_settings:
            mock_settings.DB_PATH_SHIPPING_FREIGHT = "/fake/db.db"

            mock_result = {"inserted": 15, "skipped": 5, "errors": 2}
            with patch(
                "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdi_adapter.fetch_bdi",
                new_callable=AsyncMock,
                return_value=mock_result,
            ):
                collector = BdiCollector(session)
                result = await collector._fetch_external()

                assert result.rows_inserted == 15
                assert result.rows_skipped == 5
                assert result.rows_errors == 2
                # errors > 0 → success = False
                assert result.success is False
