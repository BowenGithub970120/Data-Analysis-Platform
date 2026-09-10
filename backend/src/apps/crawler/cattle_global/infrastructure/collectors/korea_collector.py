"""Korea 数据采集器。数据来源：KREI / MAFRA。"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class KoreaCollector(BaseCollector):
    source_name: str = "korea"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD
    _update_frequency: str = "monthly:15"
    _TABLES: list[str] = ["korea_hanwoo", "korea_imports"]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.korea_krei import fetch_korea

        try:
            result = await fetch_korea(self._source_db_path, full_refresh=full_refresh)
            # 信任 adapter 的成败判定（fetch_korea 内部已统一走 evaluate_fetch_success，
            # 并在「本土源未配置 + 无真实写入」时以 success=True 干净 GATED 跳过）。
            # 此处不再二次 evaluate，避免与 adapter 的 GATED 跳过语义冲突（首次抓取
            # 0 行会被 SILENT-ZERO-GUARD 翻转为 FAIL，污染 fetch-all 健康检查）。
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=result.get("inserted", 0),
                rows_skipped=result.get("skipped", 0),
                rows_errors=result.get("errors", 0),
                success=result.get("success", False),
                error_message=result.get("error_message"),
            )
        except Exception as e:
            logger.exception("Korea fetch failed: %s", e)
            return self._error_result(e, table_name="external")
