"""Argentina 数据采集器。

数据来源：阿根廷农业部（MAGyP）公开数据。
采集方式：MAGyP CKAN API / IPCVA Agrositio HTML 解析 → 源 DB → 增量同步到目标 DB。
"""

from __future__ import annotations

import asyncio
import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)

logger = logging.getLogger(__name__)

# 每个 Argentina 子模块的独立超时上限（秒）。
# 任一子模块超时只记 error 并继续，避免单个慢模块拖垮整体。
_MAGYP_TIMEOUT = 120  # MAGyP CKAN API + Excel 下载（轻量）
_IPCVA_TIMEOUT = 120  # IPCVA Agrositio HTML 解析（轻量）
_MAG_TIMEOUT = 600  # MAG 日频回溯（冷启动从 2015 年逐日抓 11 端点 × 46 委托商，耗时最长）

# 整源预算需容纳 MAG(600s) + MAGyP(120s) + IPCVA(120s) + 冗余(360s) = 1200s
# 原默认 600s 被 MAG 单独吃光，导致 MAGyP/IPCVA 永远跑不到。


class ArgentinaCollector(BaseCollector):
    """阿根廷牛肉产业数据采集器。

    采集 MAGyP 行业指标、市场价格数据，以及 IPCVA 价格/产量数据。
    """

    source_name: str = "argentina"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD
    _fetch_timeout: int = 1200

    _TABLES: list[str] = [
        "ipcva_avg_weights",
        "ipcva_consumer_prices",
        "ipcva_precios_gancho",
        "ipcva_precios_pie",
        "ipcva_production",
        "ipcva_consumption",
        "magyp_industry_indicators",
        "magyp_cattle_price",
        "magyp_cattle_slaughter",
        "magyp_monthly_summary",
        "magyp_mercosur_price",
        "magyp_international_price",
        # MAG 11 tables
        "mag_precios_categoria",
        "mag_precios_ruca",
        "mag_movimientos",
        "mag_totales_cabezas",
        "mag_igmag",
        "mag_arrendamientos",
        "mag_entrada_provincia",
        "mag_entrada_consignatario",
        "mag_analitico_precios",
        "mag_resumen_precios",
        "mag_novillitos_401",
    ]
    # NOTE: Dropped tables (MAGyP URLs 404 or data source unavailable):
    # ipcva_consumption 已移回 _TABLES（它是 IPCVA 数据，非 MAGyP）
    # magyp_beef_prod_kt, magyp_faena_total, magyp_leche_cruda,
    # magyp_meat_export_kt, magyp_novillos_precio, magyp_slaughter_khs, magyp_steer_price
    # NOTE: SENASA tables removed (2013-2018 static snapshots, superseded by magyp_industry_indicators):
    # senasa_carne_pais, senasa_carne_rubro_mes, senasa_crns_operacion_por_especie,
    # senasa_crns_pais_por_operacion, senasa_lacteos_pais
    # NOTE: Legacy tables re-added to _TABLES for aggregator/Dashboard migration
    # (data may be static snapshots; used by ArgentinaDashboard and extractors-core):
    # magyp_cattle_price, magyp_cattle_slaughter, magyp_monthly_summary
    # NOTE: Restored to _TABLES on 2026-07-30. Original MAGyP comparison-price files
    # (Precios_Mercosur_MENSUAL.xlsx / Precios_internacionales_MENSUAL.xlsx) are 404/deleted.
    # Per ADR-002 data-governance decision, MAGyP namespace carries Argentina official data only;
    # cross-source stitching (CEPEA/USDA LMR/StatsCan/MLA) is prohibited. update_comparison_tables()
    # is now a frozen no-op. Historical rows (2015-2025, 132 each) preserved; tables frozen at 2025-12.

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 MAGyP + IPCVA + MAG 下载数据文件。

        每个子模块用 asyncio.wait_for 限制独立超时，
        单个子模块超时只记 error 并继续，不拖垮整体。
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.argentina_ipcva import (
            fetch_argentina_ipcva,
        )
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.argentina_magyp import (
            fetch_argentina_magyp,
            update_comparison_tables,
        )

        total_inserted = 0
        total_skipped = 0
        total_errors = 0

        async def _run_submodule(name: str, coro, timeout: int) -> dict:
            """运行单个 Argentina 子模块，超时视为失败（不影响后续子模块）。"""
            try:
                return await asyncio.wait_for(coro, timeout=timeout)
            except asyncio.TimeoutError:
                logger.error(
                    "Argentina %s timed out after %ds",
                    name,
                    timeout,
                )
                return {"inserted": 0, "skipped": 0, "errors": 1}
            except Exception as e:
                logger.exception("Argentina %s fetch failed: %s", name, e)
                return {"inserted": 0, "skipped": 0, "errors": 1}

        # MAGyP (CKAN API + Excel 下载)
        result = await _run_submodule(
            "MAGyP",
            fetch_argentina_magyp(self._source_db_path, full_refresh=full_refresh),
            timeout=_MAGYP_TIMEOUT,
        )
        total_inserted += result["inserted"]
        total_skipped += result["skipped"]
        total_errors += result["errors"]

        # 跨国对比价格表：按 ADR-002 已冻结（原始 Excel 404，不再跨源续更）。
        # update_comparison_tables() 现为 no-op；保留调用以维持 collector 契约，
        # 失败（error 返回或异常）均不计入 total_errors，以免阻塞主数据流。
        try:
            cmp_result = await update_comparison_tables(self._source_db_path)
            if "error" in cmp_result:
                logger.warning("Comparison table update failed (non-fatal): %s", cmp_result["error"])
            else:
                cmp_inserted = cmp_result.get("mercosur_inserted", 0) + cmp_result.get("intl_inserted", 0)
                total_inserted += cmp_inserted
                if cmp_inserted:
                    logger.info(
                        "Comparison tables updated: mercosur=%s, intl=%s",
                        cmp_result.get("mercosur_max"),
                        cmp_result.get("intl_max"),
                    )
        except Exception as e:
            logger.warning("Comparison table update error (non-fatal): %s", e)

        # IPCVA (Agrositio HTML)
        result = await _run_submodule(
            "IPCVA",
            fetch_argentina_ipcva(self._source_db_path, full_refresh=full_refresh),
            timeout=_IPCVA_TIMEOUT,
        )
        total_inserted += result["inserted"]
        total_skipped += result["skipped"]
        total_errors += result["errors"]

        # MAG (Mercado Agro Ganadero) — 日频回溯，耗时最长给独立 600s 预算
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.argentina_mag import (
            fetch_argentina_mag,
        )

        result = await _run_submodule(
            "MAG",
            fetch_argentina_mag(self._source_db_path, full_refresh=full_refresh),
            timeout=_MAG_TIMEOUT,
        )
        total_inserted += result["inserted"]
        total_skipped += result["skipped"]
        total_errors += result["errors"]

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
