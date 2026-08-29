"""FAS GATS 数据采集器。

数据来源：USDA FAS Global Agricultural Trade System
采集方式：REST API → 写入 cattle_usa.db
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


class FASGATSCollector(BaseCollector):
    """USDA FAS GATS 全球农业贸易系统采集器。

    从 USDA FAS GATS API 拉取牛肉产业链全球贸易数据
    （活牛/鲜冷牛肉/冷冻牛肉/杂碎/牛肉制品/生牛皮），
    覆盖主要贸易流向（巴西→中国、美国→日本等），
    写入 cattle_usa.db。
    """

    source_name: str = "fas_gats"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "monthly:15"

    _TABLES: list[str] = [
        "fas_gats_beef_trade",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 USDA FAS GATS API 拉取数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.fas_gats import (
            fetch_fas_gats,
        )

        try:
            result: dict[str, int] = await fetch_fas_gats(self._source_db_path, full_refresh=full_refresh)
            _success, _success_msg = evaluate_fetch_success(
                inserted=result.get("inserted", 0),
                skipped=result.get("skipped", 0),
                errors=result.get("errors", 0),
                full_refresh=full_refresh,
                is_first_fetch=self._is_first_fetch(),
                source_name=self.source_name,
            )
            return FetchResult(
                source_name=self.source_name,
                table_name="fas_gats_beef_trade",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=_success,
                error_message=_success_msg,
            )
        except Exception as e:
            logger.exception("FAS GATS fetch failed: %s", e)
            return self._error_result(e, table_name="fas_gats_beef_trade")
