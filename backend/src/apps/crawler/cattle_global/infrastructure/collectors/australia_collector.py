"""Australia 数据采集器。

数据来源：ABS 公开数据（SDMX API）。
⚠️ 数据治理（2026-09-06）：MLA 数据统一由 MLACollector 写入 cattle_australia.db
（与 ABS 同源库，原 cattle_mla.db 已并入并删除），本采集器只拉取 ABS，避免双库重复存储。
采集方式：ABS SDMX API → 源 DB → 增量同步到目标 DB。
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


class AustraliaCollector(BaseCollector):
    """澳大利亚牛肉产业数据采集器（仅 ABS 数据）。"""

    source_name: str = "australia"
    source_type: DataSourceType = DataSourceType.API
    # 2026-09-06 修复 B1：原 monthly:15 导致非 15 号手动点击更新被 should_collect 判定 SKIPPED。
    # 改为 daily：手动点击（及定时）均可触发；上游为季度发布，无新数据时由 SILENT-ZERO-GUARD 判定为空跑。
    _update_frequency: str = "daily"

    _TABLES: list[str] = [
        "aus_export_price_idx",
        "aus_meat_prod_v2",
        "aus_slaughter_v2",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 ABS SDMX API 拉取澳大利亚畜牧数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.australia_abs import fetch_australia_abs

        total_inserted = 0
        total_skipped = 0
        total_errors = 0

        # ABS（MLA 由 MLACollector 写入同一 cattle_australia.db，见 MLACollector）
        try:
            result = await fetch_australia_abs(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("ABS fetch failed: %s", e)
            total_errors += 1

        _success, _success_msg = evaluate_fetch_success(
            inserted=total_inserted,
            skipped=total_skipped,
            errors=total_errors,
            full_refresh=full_refresh,
            is_first_fetch=self._is_first_fetch(),
            source_name=self.source_name,
        )
        return FetchResult(
            source_name=self.source_name,
            table_name="external",
            rows_inserted=total_inserted,
            rows_skipped=total_skipped,
            rows_errors=total_errors,
            success=_success,
            error_message=_success_msg,
        )
