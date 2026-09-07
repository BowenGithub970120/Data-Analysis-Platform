"""仓储实现层 —— 为 Cattle Global 提供 4 个 ABC 仓储接口的具体实现。

实现类：
- SqlDataSourceRepository → DataSourceRepository
- SqlFetchTaskRepository → FetchTaskRepository
- SqlCrawlCheckpointRepository → CrawlCheckpointRepository
- SqlDataQueryRepository → DataQueryRepository
"""

from __future__ import annotations

import json
import logging
import re as _re
import sqlite3
import unicodedata
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.db.models.cattle_global.checkpoint import CrawlCheckpointORM
from backend.src.apps.crawler.cattle_global.domain.entities import (
    CrawlCheckpoint,
    DataSource,
    FetchTask,
)
from backend.src.apps.crawler.cattle_global.domain.repositories import (
    CrawlCheckpointRepository,
    DataQueryRepository,
    DataSourceRepository,
    FetchTaskRepository,
)
from backend.src.apps.crawler.cattle_global.domain.value_objects import (
    DataSourceType,
    FetchStatus,
)

logger = logging.getLogger(__name__)


def normalize_column_name(col: str) -> str:
    """归一化列名（单一真相点）：去大小写 + 去重音组合标记，保留 _ / 空格 / 斜杠 / 括号 / %。

    与架构师 ADR 规格一致，仅作用于输出层键名（query_table 行、get_table_schema 列名），
    不改变 DB schema、采集器或 SQL 中引用的真实列名。
    """
    s = col.strip().lower()
    return "".join(ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn")


def normalize_columns(columns):
    """带碰撞保护：同表内归一化重名则追加 _N 后缀并告警（当前阿根廷 30 表零冲突，此为未来防御）。"""
    seen, out = {}, []
    for c in columns:
        n = normalize_column_name(c)
        if n in seen:
            seen[n] += 1
            n = f"{n}_{seen[n]}"
            # 用 logging 或 print 告警，不要抛异常
            print(f"[WARN] COLUMN COLLISION: {c!r} -> {n!r}")
        else:
            seen[n] = 1
        out.append(n)
    return out


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 43 数据源元数据（硬编码映射，不依赖数据库表）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#
# data_class 字段（ADR-003 原始/派生数据政策，最小落地，仅标注、不强制迁移）：
#   raw        —— 采集器直接落库的源数据（各国采集表等）
#   normalized —— 经清洗/标准化后落库（usda/nass/statcan/euro 等）
#   proxy      —— 代理/替代指标（历史示例：gee_ndvi_proxy，非实测但非派生）
#   derived    —— 派生/推算数据（balance_sheet/china_beef/cost_benefit 等，
#                 不落源库则不在此标注）
# 用途：数据血缘审计与新鲜度/健康监控可按 data_class 分级校验；
#       derived/proxy 不得冒充 raw（审计 #15）。

_SOURCE_META: dict[str, dict[str, Any]] = {
    "argentina": {
        "country": "Argentina",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "argentina",
        "data_class": "raw",
        "tables": [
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
        ],
    },
    "brazil": {
        "country": "Brazil",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "brazil",
        "data_class": "raw",
        "tables": [
            "b3_bgi_futures",
            "cepea_precos",
            "ibge_slaughter_monthly",
            "ibge_slaughter_state",
            "ipea_abate12_abpebo12",
            "ipea_abate12_abpebv12",
            "ipea_abate12_abpeno12",
            "ipea_abate12_abpeva12",
            "ipea_abate12_abqubo12",
            "ipea_abate12_abqubv12",
            "ipea_abate12_abquno12",
            "ipea_abate12_abquva12",
            "ipea_deral12_prbgo12",
            "ipea_ifs12_beefb12",
            "secex_trade",
            "b3_beef_stocks",
        ],
    },
    "usa": {
        "country": "United States",
        "source_type": DataSourceType.API,
        "source_dir": "usa",
        "data_class": "normalized",
        "tables": [
            "nass_cattle_data",
            "usda_cattle_all_inventory",
            "usda_cattle_calf_crop",
            "usda_cattle_cows",
            "usda_cattle_feeding",
            "usda_cattle_heifers",
            "usda_cattle_inshipments",
            "usda_cattle_inventory",
            "usda_cattle_marketings",
            "usda_cattle_operations",
            "usda_cattle_steers",
            "usda_dairy_annual",
            "usda_dairy_cows_state",
            "usda_dairy_milk_prod",
            "usda_dairy_milk_supply",
            "usda_dairy_product_supply",
            "usda_dairy_situation",
            "usda_feeder_supply",
            "usda_heifers_herd",
            "usda_livestock_prices",
            "usda_livestock_slaughter",
            "usda_meat_stats",
            "usda_meat_supply",
            "usda_slaughter_avg_dressed_weight",
            "usda_slaughter_avg_live_weight",
            "usda_slaughter_calves_commercial",
            "usda_slaughter_cattle_commercial",
            "usda_slaughter_cattle_fi",
            "usda_slaughter_hogs_fi",
            "usda_slaughter_pct_change",
            "usda_slaughter_red_meat_comm",
            "usda_slaughter_red_meat_prod",
            "usda_slaughter_red_meat_prod_state",
            "usda_slaughter_sheep_fi",
            "usda_weekly_meat_production",
            "usda_wholesale_prices",
            "exchange_rate",
        ],
    },
    "australia": {
        "country": "Australia",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "australia",
        "data_class": "raw",
        "tables": ["aus_export_price_idx", "aus_meat_prod_v2", "aus_slaughter_v2"],
    },
    "canada": {
        "country": "Canada",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "canada",
        "data_class": "normalized",
        "tables": [
            "cattle_inventory",
            "cattle_supply_disp",
            "statcan_crop_acreage",
            "farm_prices",
            "statcan_hog_carcass_grades",
            "statcan_hog_stats",
            "livestock_value_head",
            "statcan_seed_crush",
            "statcan_sheep_supply_disp",
            "canada_federal_slaughter_weekly",
            "canada_federal_slaughter_monthly",
        ],
    },
    "europe": {
        "country": "Europe",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "europe",
        "data_class": "normalized",
        "tables": [
            "euro_meat_prod",
            "euro_milk",
            "euro_slaughter",
            "euro_price_idx",
            "euro_crop_price",
            "euro_meat_balance",
            "euro_fatprot",
            "euro_milk_price",
            "euro_cattle_herds_v2",
            "comext_beef_trade",
        ],
    },
    "new_zealand": {
        "country": "New Zealand",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "new_zealand",
        "data_class": "raw",
        "tables": ["nz_livestock", "nz_weekly_slaughter"],
    },
    "uruguay": {
        "country": "Uruguay",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "uruguay",
        "data_class": "raw",
        "tables": [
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
            "inac_precios",
            "inac_weekly_dressing_dcp3_bdd",
            "inac_weekly_dressing_grafico",
            "inac_weekly_slaughter_bovinos",
            "inac_weekly_slaughter_ovinos",
        ],
    },
    "climate": {
        "country": "Global",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "climate",
        "data_class": "raw",
        "tables": [
            "ao_aao",
            "mei",
            "mjo_vp200",
            "nao",
            "nasa_gistemp",
            "nino_sst",
            "nino_weekly",
            "olr",
            "oni",
            "pdo",
            "qbo",
            "soi",
            "teleconn",
            "tna_tsa",
            "tni",
            "whwp",
            "amo",
            "romi_daily",
            "nino34_bom",
            "atl_sst",
            "ea_wr",
            "iod",
            "iod_weekly",
            "pac_warmpool",
            "roni",
            "precip_psl",
            "tmin_psl",
            "tmax_psl",
            "wind_u_psl",
            "wind_v_psl",
            "sst_psl",
        ],
    },
    "comtrade": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "comtrade",
        "data_class": "raw",
        "tables": ["comtrade_trade", "comtrade_trade_by_partner"],
    },
    "fao": {
        "country": "Global",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "fao",
        "data_class": "raw",
        "tables": [
            "fao_prices",
            "fao_production_crops_livestock_e_areacodes",
            "fao_production_crops_livestock_e_elements",
            "fao_production_crops_livestock_e_flags",
            "fao_production_crops_livestock_e_itemcodes",
        ],
    },
    "mla": {
        "country": "Australia",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "mla",
        "data_class": "raw",
        "tables": [
            "mla_indicators",
            "mla_report10_nlrs_slaughter",
            "mla_report1_exports",
            "mla_report3_slaughter_prod",
            "mla_report4_yardings",
            "mla_report5_indicators_by_indicator",
            "mla_report6_indicators_by_saleyard",
            "mla_report7_global_cattle",
            "mla_report8_us_domestic",
            "mla_report9_us_import",
            "mla_reports_index",
            "mla_saleyards",
        ],
    },
    "grain_futures": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "grain_futures",
        "data_class": "raw",
        "tables": ["grain_futures"],
    },
    "pasture_weather": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "pasture_weather",
        "data_class": "raw",
        "tables": ["pasture_weather_daily", "pasture_weather_monthly", "pasture_drought_index"],
    },
    "pasture_pdsi": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "pasture_pdsi",
        "data_class": "raw",
        "tables": ["us_pdsi_state"],
    },
    "pasture_spei": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "pasture_spei",
        "data_class": "raw",
        "tables": ["pasture_spei"],
    },
    "pasture_soil_moisture": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "pasture_soil_moisture",
        "data_class": "raw",
        "tables": ["pasture_soil_moisture"],
    },
    "cold_storage": {
        "country": "United States",
        "source_type": DataSourceType.API,
        "source_dir": "cold_storage",
        "data_class": "raw",
        "tables": ["nass_cold_storage"],
    },
    "ers_feed_grains": {
        "country": "United States",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "ers_feed_grains",
        "data_class": "normalized",
        "tables": ["ers_feed_grains"],
    },
    "ers_livestock_outlook": {
        "country": "United States",
        "source_type": DataSourceType.PDF_DOWNLOAD,
        "source_dir": "ers_livestock_outlook",
        "data_class": "normalized",
        "tables": ["ers_livestock_outlook"],
    },
    "nass_cattle_inventory": {
        "country": "United States",
        "source_type": DataSourceType.API,
        "source_dir": "nass_cattle_inventory",
        "data_class": "normalized",
        "tables": ["nass_cattle_inventory", "nass_cattle_on_feed"],
    },
    "us_drought": {
        "country": "United States",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "us_drought",
        "data_class": "raw",
        "tables": ["us_drought_monitor"],
    },
    "mars": {
        "country": "United States",
        "source_type": DataSourceType.API,
        "source_dir": "mars",
        "data_class": "raw",
        "tables": ["mars_boxed_beef", "mars_feeder_cattle", "mars_weekly_slaughter"],
    },
    "cftc_cot": {
        "country": "United States",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "cftc_cot",
        "data_class": "raw",
        "tables": ["cftc_cot"],
    },
    "nass_pasture_crop": {
        "country": "United States",
        "source_type": DataSourceType.API,
        "source_dir": "nass_pasture_crop",
        "data_class": "normalized",
        "tables": ["nass_crop_progress"],
    },
    "agridata": {
        "country": "Europe",
        "source_type": DataSourceType.API,
        "source_dir": "agridata",
        "data_class": "normalized",
        "tables": ["agridata_beef_prices", "agridata_cereal_prices", "agridata_pigmeat_prices"],
    },
    # ━━━ Phase 1: 新增核心宏观/价格数据源 ━━━
    "ams_lmr": {
        "country": "United States",
        "source_type": DataSourceType.API,
        "source_dir": "usa",
        "data_class": "normalized",
        "tables": ["ams_lmr_cattle_prices", "ams_lmr_boxed_beef", "usda_lmprs_prices"],
    },
    "wb_pink_sheet": {
        "country": "Global",
        "source_type": DataSourceType.XLSX_DOWNLOAD,
        "source_dir": "wb_pink_sheet",
        "data_class": "raw",
        "tables": ["wb_pink_sheet"],
    },
    "imf_weo": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "imf_weo",
        "data_class": "raw",
        "tables": ["imf_weo"],
    },
    # ━━━ Phase 2: 贸易 + PSD + 增强 ━━━
    "fas_gats": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "fas_gats",
        "data_class": "normalized",
        "tables": ["fas_gats_beef_trade"],
    },
    "fas_psd": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "fas_psd",
        "data_class": "normalized",
        "tables": ["psd_data", "psd_pull_log"],
    },
    # ━━━ Phase 3: 6 个新国家 ━━━
    "mexico": {
        "country": "Mexico",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "mexico",
        "data_class": "raw",
        "tables": ["mexico_slaughter", "mexico_exports"],
    },
    "paraguay": {
        "country": "Paraguay",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "paraguay",
        "data_class": "raw",
        "tables": ["paraguay_slaughter", "paraguay_exports"],
    },
    "japan_estat": {
        "country": "Japan",
        "source_type": DataSourceType.API,
        "source_dir": "japan",
        "data_class": "raw",
        "tables": [
            "japan_estat_slaughter",
            "japan_estat_production",
            "japan_estat_price",
            "japan_estat_inventory",
            "japan_estat_trade",
        ],
    },
    "korea": {
        "country": "South Korea",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "korea",
        "data_class": "raw",
        "tables": ["korea_hanwoo", "korea_imports"],
    },
    "uk": {
        "country": "United Kingdom",
        "source_type": DataSourceType.CSV_DOWNLOAD,
        "source_dir": "uk",
        "data_class": "raw",
        "tables": ["uk_deadweight_prices", "uk_slaughterings", "uk_retail_prices"],
    },
    # ━━━ 之前遗漏的采集器（COLLECTOR_REGISTRY 中存在但 _SOURCE_META 缺失）━━━
    "wasde": {
        "country": "United States",
        "source_type": DataSourceType.API,
        "source_dir": "wasde",
        "data_class": "raw",
        "tables": ["wasde_data"],
    },
    "nass_pasture_condition": {
        "country": "United States",
        "source_type": DataSourceType.API,
        "source_dir": "nass_pasture_condition",
        "data_class": "normalized",
        "tables": ["nass_pasture_condition"],
    },
    "pasture_weather_125": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "pasture_weather_125",
        "data_class": "raw",
        "tables": ["pasture_weather_125"],
    },
    "grace": {
        "country": "Global",
        "source_type": DataSourceType.API,
        "source_dir": "grace",
        "data_class": "raw",
        "tables": ["grace_tws"],
    },
}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DataSourceRepository 实现
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class SqlDataSourceRepository(DataSourceRepository):
    """DataSource 仓储 —— 从硬编码元数据 + 配置文件构建数据源列表。

    数据源定义来自 _SOURCE_META 表，运行时状态来自 CrawlCheckpointORM。
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    async def get_by_name(self, name: str) -> DataSource | None:
        """按名称获取数据源。

        Args:
            name: 数据源唯一名称（如 'argentina'）

        Returns:
            DataSource 实体或 None
        """
        meta = _SOURCE_META.get(name)
        if meta is None:
            return None

        # 从 checkpoint 获取最后采集时间
        last_fetched: datetime | None = None
        table_count: int = 0
        try:
            result = (
                self._session.execute(
                    text(
                        "SELECT MAX(last_fetched) as last_fetched, COUNT(*) as cnt "
                        "FROM crawl_checkpoint WHERE source_name = :source"
                    ),
                    {"source": name},
                )
                .mappings()
                .first()
            )
            if result:
                last_fetched = result.get("last_fetched")
                table_count = result.get("cnt", 0) or 0
        except Exception:
            logger.exception("Unexpected error in _base_repositories")

            pass

        return DataSource(
            name=name,
            country=meta["country"],
            source_type=meta["source_type"],
            # 2026-08-27：enabled 由 _SOURCE_META 配置驱动（默认 True），
            # 不再硬编码 True —— 使死源下线真正生效。
            enabled=bool(meta.get("enabled", True)),
            last_fetched=last_fetched,
            table_count=table_count,
        )

    async def get_all(self) -> list[DataSource]:
        """获取所有已注册数据源。

        使用单次 GROUP BY 查询批量获取所有 checkpoint 数据，
        避免循环中 43 次独立 DB 查询（N+1 问题）。

        Returns:
            DataSource 实体列表
        """
        # 单次查询所有 checkpoint 的聚合数据
        checkpoint_map: dict[str, tuple[datetime | None, int]] = {}
        try:
            names = tuple(_SOURCE_META.keys())
            if not names:
                result = []
            else:
                placeholders = ",".join([f":n_{i}" for i in range(len(names))])
                params = {f"n_{i}": name for i, name in enumerate(names)}
                result = (
                    self._session.execute(
                        text(
                            "SELECT source_name, MAX(last_fetched) as last_fetched, COUNT(*) as cnt "
                            "FROM crawl_checkpoint "
                            f"WHERE source_name IN ({placeholders}) "
                            "GROUP BY source_name"
                        ),
                        params,
                    )
                    .mappings()
                    .all()
                )
            for row in result:
                checkpoint_map[row["source_name"]] = (row.get("last_fetched"), row.get("cnt", 0) or 0)
        except Exception:
            logger.exception("Unexpected error in _base_repositories.get_all")

        results: list[DataSource] = []
        for name, meta in _SOURCE_META.items():
            last_fetched, table_count = checkpoint_map.get(name, (None, 0))
            results.append(
                DataSource(
                    name=name,
                    country=meta["country"],
                    source_type=meta["source_type"],
                    # 2026-08-27：enabled 由 _SOURCE_META 配置驱动（默认 True）。
                    enabled=bool(meta.get("enabled", True)),
                    last_fetched=last_fetched,
                    table_count=table_count,
                )
            )
        return results

    async def save(self, source: DataSource) -> None:
        """保存数据源状态（更新 checkpoint 中的元数据）。

        目前仅支持更新 enabled 状态，完整持久化由 checkpoint 仓储处理。

        Args:
            source: 数据源实体
        """
        if not source.enabled:
            logger.info("DataSource '%s' disabled", source.name)
        # 数据源核心状态由 CrawlCheckpoint 跟踪，此处仅记录日志
        self._session.commit()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# FetchTaskRepository 实现
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class SqlFetchTaskRepository(FetchTaskRepository):
    """FetchTask 仓储 —— 将采集任务记录映射到 crawl_checkpoint 表。

    每个 FetchTask 对应一次数据采集执行，持久化为一条 checkpoint 记录。
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    async def get_by_id(self, task_id: str) -> FetchTask | None:
        """按 ID 获取采集任务。

        task_id 格式: "{source_name}:{table_name}"
        """
        parts = task_id.split(":", 1)
        if len(parts) != 2:
            return None
        source_name, table_name = parts

        orm = self._session.query(CrawlCheckpointORM).filter_by(source_name=source_name, table_name=table_name).first()
        if orm is None:
            return None

        return FetchTask(
            task_id=f"{orm.source_name}:{orm.table_name}",
            source_name=orm.source_name,
            status=FetchStatus.COMPLETED,
            completed_at=orm.last_fetched,
            rows_fetched=orm.total_rows,
        )

    async def get_by_source(self, source_name: str, limit: int = 50) -> list[FetchTask]:
        """获取指定数据源的最近采集任务（按最后采集时间倒序）。"""
        orms = (
            self._session.query(CrawlCheckpointORM)
            .filter_by(source_name=source_name)
            .order_by(CrawlCheckpointORM.last_fetched.desc().nullslast())
            .limit(limit)
            .all()
        )

        return [
            FetchTask(
                task_id=f"{o.source_name}:{o.table_name}",
                source_name=o.source_name,
                status=FetchStatus.COMPLETED,
                completed_at=o.last_fetched,
                rows_fetched=o.total_rows,
            )
            for o in orms
        ]

    async def save(self, task: FetchTask) -> None:
        """保存采集任务记录（原子 upsert，使用 session.merge() 避免 TOCTOU 竞态）。

        先查询已有记录的 PK，再构造带 PK 的 transient ORM 实例，
        通过 session.merge() 实现原子 INSERT-or-UPDATE。
        merge() 在 Session 事务内执行 SELECT → INSERT/UPDATE，
        消除了原 SELECT → if-None-add → UPDATE 三步间的竞态窗口。

        数据治理（2026-08-27 R1）：task_id 格式为 "{source}:{uuid.hex[:12]}"，
        其 table_name 段通常是 UUID 垃圾值。旧实现直接把该段写入
        crawl_checkpoint，导致 93.5% 的 checkpoint 行是 UUID 表名。修复：
        - 首选真实表清单 `_SOURCE_META['tables']` **逐表** upsert；
        - 兼容：若 task_id 的 table 段是真实表名（非 UUID 形如纯 hex、非 "error"），
          也写入 checkpoint（既有调用方/测试传真实表名时仍生效）；
        - 无任何真实表清单时不为空转源写 checkpoint（跳过），杜绝 UUID 垃圾行。
        存量垃圾行清理由数据 worker 另行处理，本方法只改写入逻辑。
        """
        tables = list(_SOURCE_META.get(task.source_name, {}).get("tables") or [])

        # 兼容真实表名形式的 task_id 段（如 "argentina:senasa_cattle_inventory"）
        _parts = task.task_id.split(":", 1)
        if len(_parts) == 2:
            _candidate = _parts[1]
            if (
                _candidate
                and _candidate != "error"
                and not _re.fullmatch(r"[0-9a-f]{8,32}", _candidate)
                and _candidate not in tables
            ):
                tables.append(_candidate)

        if not tables:
            logger.debug(
                "SqlFetchTaskRepository.save: no real table list for source '%s', "
                "skipping checkpoint write (avoid UUID junk rows)",
                task.source_name,
            )
            return

        for table_name in tables:
            # 查询已有记录的 PK（用于 merge 身份匹配）
            existing_pk = (
                self._session.query(CrawlCheckpointORM.id)
                .filter_by(source_name=task.source_name, table_name=table_name)
                .first()
            )

            # 构造 transient ORM 实例，携带完整状态
            orm = CrawlCheckpointORM(
                source_name=task.source_name,
                table_name=table_name,
                total_rows=task.rows_fetched,
                last_fetched=task.completed_at,
            )
            if existing_pk is not None:
                orm.id = existing_pk[0]
            if task.error_message:
                orm.extra_state = json.dumps({"error": task.error_message}, ensure_ascii=False)

            self._session.merge(orm)

        self._session.commit()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CrawlCheckpointRepository 实现
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class SqlCrawlCheckpointRepository(CrawlCheckpointRepository):
    """CrawlCheckpoint 仓储 —— 读写 crawl_checkpoint 表。

    支持增量采集断点管理：记录每个 (source_name, table_name) 的最后采集位置。
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    async def get(self, source_name: str, table_name: str) -> CrawlCheckpoint | None:
        """获取指定数据源 + 表的检查点。"""
        orm = self._session.query(CrawlCheckpointORM).filter_by(source_name=source_name, table_name=table_name).first()
        if orm is None:
            return None

        return CrawlCheckpoint(
            source_name=orm.source_name,
            table_name=orm.table_name,
            last_key=orm.last_key,
            last_fetched=orm.last_fetched,
            total_rows=orm.total_rows,
            extra_state=orm.extra_state,
            incremental_column=orm.incremental_column or "date",
        )

    async def save(self, checkpoint: CrawlCheckpoint) -> None:
        """保存（原子 upsert）检查点，使用 session.merge() 避免 TOCTOU 竞态。

        先查询已有记录的 PK，再构造带 PK 的 transient ORM 实例，
        通过 session.merge() 实现原子 INSERT-or-UPDATE。
        merge() 在 Session 事务内执行 SELECT → INSERT/UPDATE，
        消除了原 SELECT → if-None-add → UPDATE 三步间的竞态窗口。
        """
        # 查询已有记录的 PK（用于 merge 身份匹配）
        existing_pk = (
            self._session.query(CrawlCheckpointORM.id)
            .filter_by(
                source_name=checkpoint.source_name,
                table_name=checkpoint.table_name,
            )
            .with_for_update()
            .first()
        )

        # 构造 transient ORM 实例，携带完整状态
        orm = CrawlCheckpointORM(
            source_name=checkpoint.source_name,
            table_name=checkpoint.table_name,
            last_key=checkpoint.last_key,
            last_fetched=checkpoint.last_fetched,
            total_rows=checkpoint.total_rows,
            extra_state=checkpoint.extra_state,
            incremental_column=checkpoint.incremental_column,
        )
        if existing_pk is not None:
            orm.id = existing_pk[0]

        self._session.merge(orm)
        self._session.commit()

    async def list_by_source(self, source_name: str) -> list[CrawlCheckpoint]:
        """列出指定数据源的所有检查点。"""
        orms = (
            self._session.query(CrawlCheckpointORM)
            .filter_by(source_name=source_name)
            .order_by(CrawlCheckpointORM.table_name)
            .all()
        )

        return [
            CrawlCheckpoint(
                source_name=o.source_name,
                table_name=o.table_name,
                last_key=o.last_key,
                last_fetched=o.last_fetched,
                total_rows=o.total_rows,
                extra_state=o.extra_state,
                incremental_column=o.incremental_column or "date",
            )
            for o in orms
        ]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DataQueryRepository 实现
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class SqlDataQueryRepository(DataQueryRepository):
    """DataQuery 仓储 —— sqlite3 直连源 DB，不经 unified.db 反射表。

    用于前端数据浏览、搜索和统计。
    查询时用 sqlite3 直连源 DB，表名不带 source 前缀。
    Checkpoint 查询仍使用 SQLAlchemy ORM（cattle_global.db）。
    """

    # 安全白名单：允许查询的数据源
    _ALLOWED_SOURCES: frozenset[str] = frozenset(_SOURCE_META.keys())

    def __init__(self, session: Session | None = None) -> None:
        """初始化 DataQuery 仓储。

        Args:
            session: 可选 SQLAlchemy Session，仅用于 get_stats() 中查询
                     crawl_checkpoint 表。如果为 None，get_stats() 不返回 last_updated。
        """
        self._session = session

    # ━━━ Private helpers ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _get_source_db_path(self, source_name: str) -> str:
        """从 settings.DB_PATHS 获取源 DB 路径。

        Args:
            source_name: 数据源名称（如 'argentina'）

        Returns:
            源 DB 的绝对路径字符串

        Raises:
            ValueError: 如果 source_name 不在白名单或 settings.DB_PATHS 中
        """
        if source_name not in self._ALLOWED_SOURCES:
            raise ValueError(f"Unknown source: {source_name}")
        db_path = settings.DB_PATHS.get(source_name)
        if db_path is None:
            raise ValueError(f"Source '{source_name}' not found in settings.DB_PATHS")
        return str(db_path)

    def get_db_path(self, source_name: str) -> str:
        """获取数据源对应的 SQLite 数据库文件路径（公开接口）。

        委托给 _get_source_db_path 实现。
        """
        return self._get_source_db_path(source_name)

    # 系统表名黑名单：这些表承载采集状态/元数据，不应通过通用数据端点对外暴露。
    # 2026-09-02 端到端审计：/data/{source}/{table} 曾可查询 _fetch_state/crawl_checkpoint，
    # 本黑名单拒绝所有 _ 前缀 + 已知系统表（_downloaded_files / _meta_* / _fetch_state /
    # _uk_cache 等以 _ 开头；fetch_state / crawl_checkpoint / import_log / sqlite_sequence 为显式名）。
    _SYSTEM_TABLE_PREFIXES: tuple[str, ...] = ("_", "sqlite_")
    _SYSTEM_TABLE_NAMES: frozenset[str] = frozenset(
        {"fetch_state", "crawl_checkpoint", "import_log", "sqlite_sequence"}
    )

    @staticmethod
    def _safe_table_name(table_name: str) -> str:
        """返回安全的表名（直接返回，不带 source 前缀）。

        表名在源 DB 中不携带前缀，仅做基本注入清理。
        通过正则白名单验证表名格式，并拒绝系统表黑名单。

        Args:
            table_name: 原始表名

        Returns:
            清理后的表名

        Raises:
            ValueError: 表名不合法或命中系统表黑名单
        """
        cleaned = table_name.replace('"', "").replace(";", "").replace("'", "")
        import re as _re

        if not _re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", cleaned):
            raise ValueError(f"Invalid table name: {table_name!r}")
        if (
            cleaned.startswith(SqlDataQueryRepository._SYSTEM_TABLE_PREFIXES)
            or cleaned in SqlDataQueryRepository._SYSTEM_TABLE_NAMES
        ):
            raise ValueError(f"System table access is not allowed: {table_name!r}")
        return cleaned

    @staticmethod
    def _safe_column_name(columns: list[str], column: str) -> str:
        """验证列名是否在给定列列表中。

        Args:
            columns: 有效列名列表
            column: 待验证的列名

        Returns:
            清理后的安全列名

        Raises:
            ValueError: 如果列名不在有效列表中
        """
        safe_col = column.replace('"', "").replace(";", "").replace("'", "")
        if safe_col not in columns:
            raise ValueError(f"Unknown column '{safe_col}'")
        return safe_col

    # ━━━ Public query methods ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def query_table(
        self,
        source_name: str,
        table_name: str,
        filters: dict[str, Any] | None = None,
        page: int = 1,
        page_size: int = 50,
        date_range: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """分页查询指定源 DB 中表的数据。

        用 sqlite3 直连源 DB，表名不带 source 前缀。
        所有列名经过安全验证，使用参数化查询。

        Args:
            source_name: 数据源名称
            table_name: 表名（不含 source 前缀）
            filters: 列过滤条件
            page: 页码（从 1 开始）
            page_size: 每页条数
            date_range: 日期范围过滤 {"start": "YYYY-MM-DD", "end": "YYYY-MM-DD"}

        Returns:
            {"rows": [...], "total": int, "page": int, "page_size": int}
        """
        db_path = self._get_source_db_path(source_name)
        safe_table = self._safe_table_name(table_name)

        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        try:
            # 获取列名列表
            cursor = conn.execute(f'SELECT * FROM "{safe_table}" LIMIT 0')
            columns: list[str] = [d[0] for d in cursor.description] if cursor.description else []

            # 构建 WHERE 子句（先建好，count 和 data 复用）
            where_clauses: list[str] = []
            params: list[Any] = []
            if filters:
                for col, val in filters.items():
                    safe_col = self._safe_column_name(columns, col)
                    where_clauses.append(f'"{safe_col}" = ?')
                    params.append(val)
            where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

            # 日期范围过滤：自动检测日期列
            # 优先 date/period/periodo/end_date/ref_date 单列；若无，回退到 year+month 组合列
            if date_range and columns:
                date_col = None
                for candidate in ("period_norm", "date", "period", "periodo", "end_date", "ref_date"):
                    if candidate in columns:
                        date_col = candidate
                        break
                if date_col:
                    safe_date_col = self._safe_column_name(columns, date_col)
                    col_ref = f'"{safe_date_col}"'
                    if date_range.get("start"):
                        where_clauses.append(f"{col_ref} >= ?")
                        params.append(date_range["start"])
                    if date_range.get("end"):
                        where_clauses.append(f"{col_ref} <= ?")
                        params.append(date_range["end"])
                    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
                elif "year" in columns and "month" in columns:
                    # 气候表等使用 year+month 分列存储（如 2024/6）
                    safe_year = self._safe_column_name(columns, "year")
                    safe_month = self._safe_column_name(columns, "month")
                    if date_range.get("start"):
                        start_year = int(date_range["start"][:4])
                        start_month = int(date_range["start"][5:7]) if len(date_range["start"]) >= 7 else 1
                        where_clauses.append(f'("{safe_year}" > ? OR ("{safe_year}" = ? AND "{safe_month}" >= ?))')
                        params.extend([start_year, start_year, start_month])
                    if date_range.get("end"):
                        end_year = int(date_range["end"][:4])
                        end_month = int(date_range["end"][5:7]) if len(date_range["end"]) >= 7 else 12
                        where_clauses.append(f'("{safe_year}" < ? OR ("{safe_year}" = ? AND "{safe_month}" <= ?))')
                        params.extend([end_year, end_year, end_month])
                    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
                elif "year" in columns:
                    # 仅 year 列（如 oni/roni 表）：按年份范围过滤
                    safe_year = self._safe_column_name(columns, "year")
                    if date_range.get("start"):
                        start_year = int(date_range["start"][:4])
                        where_clauses.append(f'"{safe_year}" >= ?')
                        params.append(start_year)
                    if date_range.get("end"):
                        end_year = int(date_range["end"][:4])
                        where_clauses.append(f'"{safe_year}" <= ?')
                        params.append(end_year)
                    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

            # 获取总行数（同样受 filter 影响，避免跨国源 total 报 75509 误导分页）
            count_sql = f'SELECT COUNT(*) FROM "{safe_table}" {where_sql}'
            count_cursor = conn.execute(count_sql, list(params))
            total: int = count_cursor.fetchone()[0]

            offset = (page - 1) * page_size

            # 日期列候选链：按优先级选择排序列，保证分页/sample 拿到最新数据
            DATE_COLUMN_CANDIDATES = ("end_date", "date", "calendar_date", "time", "year")
            order_sql = ""
            for candidate in DATE_COLUMN_CANDIDATES:
                if candidate in columns:
                    safe_candidate = self._safe_column_name(columns, candidate)
                    order_sql = f'ORDER BY "{safe_candidate}" DESC'
                    break

            query = f'SELECT * FROM "{safe_table}" {where_sql} {order_sql} LIMIT ? OFFSET ?'
            params.extend([page_size, offset])

            cursor = conn.execute(query, params)
            rows_raw = cursor.fetchall()
            col_names = [d[0] for d in cursor.description] if cursor.description else []
            # P3 根因修复（缺口1）：用带碰撞保护的 normalize_columns 一次性算出受保护列名，
            # 再逐行 zip，避免逐键 normalize_column_name 在重名时静默覆盖丢列。
            # 内部 SQL/WHERE/ORDER BY 仍使用原始 columns，不受影响。
            norm_names = normalize_columns(col_names)

            return {
                "rows": [{norm_names[i]: row[i] for i in range(len(norm_names))} for row in rows_raw],
                "total": total,
                "page": page,
                "page_size": page_size,
            }
        finally:
            conn.close()

    async def get_table_schema(self, source_name: str, table_name: str) -> dict[str, Any]:
        """获取源 DB 中表的结构（列名 + 类型 + 行数）。

        用 sqlite3 直连源 DB，PRAGMA table_info 获取列信息。

        Args:
            source_name: 数据源名称
            table_name: 表名（不含 source 前缀）

        Returns:
            {"columns": [{"name": str, "type": str}, ...], "row_count": int}
        """
        db_path = self._get_source_db_path(source_name)
        safe_table = self._safe_table_name(table_name)

        conn = sqlite3.connect(db_path)
        try:
            # PRAGMA table_info 返回列信息
            cols_cursor = conn.execute(f'PRAGMA table_info("{safe_table}")')
            cols_rows = cols_cursor.fetchall()
            # P3 根因修复（缺口1）：用带碰撞保护的 normalize_columns 算出受保护列名，
            # 再组装 {"name": n, "type": r[2]}，避免逐键 normalize_column_name 重名时静默覆盖。
            norm_names = normalize_columns([r[1] for r in cols_rows])
            columns = [{"name": norm_names[i], "type": cols_rows[i][2]} for i in range(len(norm_names))]

            # 获取行数
            row_cursor = conn.execute(f'SELECT COUNT(*) FROM "{safe_table}"')
            row_count: int = row_cursor.fetchone()[0]

            return {"columns": columns, "row_count": row_count}
        finally:
            conn.close()

    async def list_tables(self, source_name: str | None = None) -> list[dict[str, Any]]:
        """列出所有源 DB 中的表（可按数据源过滤）。

        用 sqlite3 直连每个源 DB，查 sqlite_master。
        表名不带 source 前缀，full_name 等于 table。

        Args:
            source_name: 可选数据源名称过滤，None 表示遍历所有数据源

        Returns:
            [{"source": str, "table": str, "full_name": str, "row_count": int}, ...]
        """
        results: list[dict[str, Any]] = []

        if source_name is not None:
            sources_to_check: list[str] = [source_name]
        else:
            sources_to_check = list(self._ALLOWED_SOURCES)

        for src in sources_to_check:
            if src not in self._ALLOWED_SOURCES:
                continue

            db_path = settings.DB_PATHS.get(src)
            if db_path is None or not __import__("os").path.exists(str(db_path)):
                continue

            conn = sqlite3.connect(str(db_path))
            try:
                cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
                for (tbl_name,) in cursor.fetchall():
                    # 跳过 SQLite 内部表
                    if tbl_name.startswith("sqlite_"):
                        continue

                    row_cursor = conn.execute(f'SELECT COUNT(*) FROM "{tbl_name}"')
                    row_count: int = row_cursor.fetchone()[0]

                    results.append(
                        {
                            "source": src,
                            "table": tbl_name,
                            "full_name": tbl_name,
                            "row_count": row_count,
                        }
                    )
            finally:
                conn.close()

        return results

    async def get_stats(self, source_name: str | None = None) -> dict[str, Any]:
        """获取数据统计概览。

        遍历源 DB 计算 total_sources / total_tables / total_rows。
        last_updated 从 cattle_global.db 的 crawl_checkpoint 读取（需 Session）。

        Args:
            source_name: 可选数据源名称过滤

        Returns:
            {"total_sources": int, "total_tables": int, "total_rows": int,
             "last_updated": str | None}
        """
        tables = await self.list_tables(source_name=source_name)

        total_tables = len(tables)
        total_rows = sum(t["row_count"] for t in tables)
        sources = {t["source"] for t in tables}

        # 获取最后更新时间（从 cattle_global.db 的 crawl_checkpoint 表）
        last_updated: str | None = None
        if self._session is not None:
            try:
                cp = (
                    self._session.query(CrawlCheckpointORM)
                    .order_by(CrawlCheckpointORM.last_fetched.desc().nullslast())
                    .first()
                )
                if cp and cp.last_fetched:
                    last_updated = cp.last_fetched.isoformat()
            except Exception:
                logger.exception("Unexpected error in _base_repositories")

                pass

        return {
            "total_sources": len(sources),
            "total_tables": total_tables,
            "total_rows": total_rows,
            "last_updated": last_updated,
        }
