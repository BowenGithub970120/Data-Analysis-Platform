"""Argentina 数据采集器。

数据来源：阿根廷农业部（MAGyP）公开数据。
采集方式：MAGyP CKAN API / IPCVA Agrositio HTML 解析 → 源 DB → 增量同步到目标 DB。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class ArgentinaCollector(BaseCollector):
    """阿根廷牛肉产业数据采集器。

    采集 MAGyP 行业指标、市场价格数据，以及 IPCVA 价格/产量数据。
    """

    source_name: str = "argentina"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD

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
        "magyp_mercosur_price_v2",
        "magyp_international_price",
        "magyp_international_price_v2",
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
    # (Precios_Mercosur_MENSUAL.xlsx / Precios_internacionales_MENSUAL.xlsx) are 404/deleted,
    # but data is now incrementally updated via update_comparison_tables() using alternative
    # sources (Argentina workbook / CEPEA / USDA LMR / StatsCan / MLA).
    # Historical rows (2015-2025, 132 each) preserved; new rows appended incrementally.

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 MAGyP + IPCVA 下载数据文件。"""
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

        # MAGyP
        try:
            result = await fetch_argentina_magyp(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("MAGyP fetch failed: %s", e)
            total_errors += 1

        # 跨国对比价格表增量续更（原始 Excel 404，用替代源）
        # 设计：续更是非关键路径，失败（error 返回或异常）均不计入 total_errors，
        # 以免阻塞主 MAGyP/IPCVA/MAG 数据流（Archi 审查 #5 / Cody 审查 #5）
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

        # IPCVA (Agrositio)
        try:
            result = await fetch_argentina_ipcva(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("IPCVA fetch failed: %s", e)
            total_errors += 1

        # MAG (Mercado Agro Ganadero)
        try:
            from backend.src.apps.crawler.cattle_global.infrastructure.adapters.argentina_mag import (
                fetch_argentina_mag,
            )

            result = await fetch_argentina_mag(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("MAG fetch failed: %s", e)
            total_errors += 1

        return FetchResult(
            source_name=self.source_name,
            table_name="external",
            rows_inserted=total_inserted,
            rows_skipped=total_skipped,
            rows_errors=total_errors,
            success=(total_errors == 0),
        )
