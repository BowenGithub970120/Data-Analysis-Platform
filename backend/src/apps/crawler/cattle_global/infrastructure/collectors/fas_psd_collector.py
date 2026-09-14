"""FAS PSD 数据采集器（Wrapper）。

包装已有的 UsdaPsdPuller 为统一采集器接口。
数据来源：USDA FAS Production, Supply and Distribution (PS&D)
写入 global_psd.db 的 psd_* 表（由 GlobalPsdRepository 管理）。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)

logger = logging.getLogger(__name__)


class FASPSDCollector(BaseCollector):
    """USDA FAS PS&D 全球供需数据采集器（Wrapper）。

    包装 UsdaPsdPuller，统一到采集器接口。
    数据写入 global_psd.db（GlobalPsdRepository 管理）。
    """

    source_name: str = "fas_psd"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "monthly:15"

    # PS&D 表由 GlobalPsdRepository 管理，这里仅声明。
    #
    # 2026-09-14 修复：原声明为 ["psd_data", "psd_pull_log"]，但 GlobalPsdRepository
    # 实际落库的是 **psd_raw / psd_commodities / psd_countries**（global_psd.db 中
    # 并不存在 psd_data 表）。后果：
    #   BaseCollector._is_first_fetch() 逐表探测 _TABLES 判空，psd_data 不存在 →
    #   恒返回 True → 一旦上游无新数据（增量 upsert 差量为 0），
    #   evaluate_fetch_success 的 SILENT-ZERO-GUARD 就把本源判成 FAIL
    #   （本轮实测：拉取成功、3927 行已入库、0 error，却报 FAIL）。
    # 对齐真实表名后，非首次抓取的 0 差量会正确落到 NO_NEW。
    _TABLES: list[str] = [
        "psd_raw",
        "psd_commodities",
        "psd_countries",
        "china_beef_cost_benefit",
        "psd_pull_log",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """通过 UsdaPsdPuller 拉取 PS&D 数据。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.db.usda_psd_puller import (
            UsdaPsdPuller,
        )

        try:
            puller = UsdaPsdPuller()
            result: dict = await puller.pull_all(trigger="collector", full_refresh=full_refresh)

            status = result.get("status", "failed")
            success = status in ("success", "partial")
            _errors = 0 if success else 1
            _success, _success_msg = evaluate_fetch_success(
                inserted=result.get("records_inserted", 0),
                skipped=0,
                errors=_errors,
                full_refresh=full_refresh,
                is_first_fetch=self._is_first_fetch(),
                source_name=self.source_name,
            )

            return FetchResult(
                source_name=self.source_name,
                table_name="psd_data",
                rows_inserted=result.get("records_inserted", 0),
                rows_skipped=0,
                rows_errors=_errors,
                success=_success,
                error_message=_success_msg,
            )
        except Exception as e:
            logger.exception("FAS PSD fetch failed: %s", e)
            return self._error_result(e, table_name="psd_data")
