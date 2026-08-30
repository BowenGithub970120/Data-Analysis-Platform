"""Uruguay 数据采集器。

采集方式：外部数据源 → 源 DB → 增量同步到目标 DB。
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


class UruguayCollector(BaseCollector):
    """乌拉圭牛肉产业数据采集器。

    采集 INAC 屠宰量、价格、出口数据等。
    """

    source_name: str = "uruguay"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD
    # 取消月频冻结：原 "monthly:15" 导致整源仅在每月 15 号运行，
    # 周度/月度量表长期滞后。改为 "daily" 确保调度期次内始终可重新抓取；
    # 抓取幂等（row_hash 主键 + INSERT OR IGNORE），重复抓取不会产生重复行。
    # 显式 full_refresh 调用仍可绕过频率限制强制全量。
    _update_frequency: str = "daily"

    _TABLES: list[str] = [
        "inac_annual_slaughter_faenaxdpto_1991_al_2000",
        "inac_annual_slaughter_faenaxdpto_2001",
        "inac_annual_slaughter_faenaxdpto_2002_en_adelante",
        "inac_annual_slaughter_tabla_din_mica_1",
        "inac_exportacion_destino",
        "inac_exportacion_evolucion",
        "inac_exportacion_exportador",
        "inac_exportacion_mercados",
        "inac_exportacion_producto",
        "inac_faena_bovinos_mensual",
        "inac_faena_edad",
        "inac_faena_especie",
        "inac_faena_establecimiento",
        "inac_faena_establecimiento_mes",
        "inac_faena_peso_categoria",
        "inac_faena_peso_especie",
        "inac_monthly_slaughter_serie_faena",
        "inac_monthly_weights_bovinos",
        "inac_precios",
        "inac_weekly_dressing_dcp3_bdd",
        "inac_weekly_dressing_grafico",
        "inac_weekly_slaughter_bovinos",
        "inac_weekly_slaughter_ovinos",
        # 2026-08-30 扩展覆盖：其余 6 个 INAC Power BI 报告（publico/equinos/rhe_bov/rhe_ov/cuero/ganado/minorista）
        "inac_precios_publico",
        "inac_precios_equinos",
        "inac_rhe_bovinos",
        "inac_rhe_ovinos",
        "inac_precios_cuero",
        "inac_exportacion_ganado_en_pie",
        "inac_precios_minorista",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从外部数据源拉取数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.uruguay_adapter import fetch_uruguay

        try:
            result = await fetch_uruguay(self._source_db_path, full_refresh=full_refresh)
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
                table_name="external",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=_success,
                error_message=_success_msg,
            )
        except Exception as e:
            logger.exception("Fetch failed: %s", e)
            return self._error_result(e, table_name="external")
