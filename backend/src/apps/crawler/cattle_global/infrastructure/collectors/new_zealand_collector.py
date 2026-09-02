"""New Zealand 数据采集器。

数据来源：Stats NZ / MPI 公开数据。
采集方式：Stats NZ API → 源 DB → 增量同步到目标 DB。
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


class NewZealandCollector(BaseCollector):
    """新西兰牛肉产业数据采集器。

    采集 Stats NZ 存栏量、屠宰量、出口数据等。
    """

    source_name: str = "new_zealand"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "monthly:15"

    _TABLES: list[str] = [
        "nz_livestock",
        "nz_weekly_slaughter",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """拉取新西兰数据：Stats NZ 存栏量 + NZ Meat Board 周度出口屠宰。

        两个源相互独立，任一失败不影响另一个（各自 errors 累加后统一判定）。
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.new_zealand_adapter import (
            fetch_new_zealand,
            fetch_nz_weekly_slaughter,
        )

        try:
            result = await fetch_new_zealand(self._source_db_path, full_refresh=full_refresh)
        except Exception as e:
            logger.exception("Stats NZ fetch failed: %s", e)
            result = {"inserted": 0, "skipped": 0, "errors": 1}

        # NZ Meat Board 周度屠宰（独立源：nzmeatboard.org CSV，无需 API key）
        try:
            nzmb = await fetch_nz_weekly_slaughter(self._source_db_path, full_refresh=full_refresh)
        except Exception as e:
            logger.exception("NZ Meat Board weekly slaughter fetch failed: %s", e)
            nzmb = {"inserted": 0, "skipped": 0, "errors": 1}

        total_inserted = result.get("inserted", 0) + nzmb.get("inserted", 0)
        total_skipped = result.get("skipped", 0) + nzmb.get("skipped", 0)
        total_errors = result.get("errors", 0) + nzmb.get("errors", 0)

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
