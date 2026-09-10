"""墨西哥 SENASICA / SIAP 数据下载适配器。

数据来源：
- 主: SIAP (Servicio de Información Agroalimentaria y Pesquera) / SENASICA 公开数据
  - 屠宰量（牲畜存栏/屠宰）官方发布页（Excel/CSV 下载）：
    - SIAP 畜牧生产年度结算: https://nube.agricultura.gob.mx/cierre_pecuario/
    - SIAP 畜牧生产月度进展: http://www.infosiap.siap.gob.mx/repoAvance_siap_gb/pecResumen.jsp
    - SENASICA 牛产业链统计: https://www.gob.mx/senasica （"Cadena productiva de la carne de bovino"）
  - 贸易数据: UN Comtrade (牛肉 HS 0201/0202，由共享基类直连)
- 降级: 无真实源时如实返回 0 行（不臆造）

写入 cattle_mexico.db 的表：
- mexico_slaughter: 屠宰量 (月/年×州×品类)
- mexico_exports: 牛肉出口 (月×目的国)

注意: 墨西哥政府数据通过 Excel/CSV 发布，无公开 REST API（沙箱亦不可达上述站点）。
【接入真实源（2026-09-08 修复）】把官方下载的 Excel/CSV 放到本地后二选一即可让
`fetch mexico` 真实写入屠宰数据（source 标记为 'SIAP'）：
  1) 设 `MEXICO_SIAP_DATA_URL=<本地文件绝对路径 .csv/.xlsx>`（会作为首选候选，直接读盘）；或
  2) 设 `MEXICO_SIAP_DATA_DIR=<本地目录>`，目录内首个可解析的 .csv/.xlsx 被读取。
文件列名需含可被关键字识别的：日期(año/ano/year/fecha/date…)、州(estado/state/entidad…)、
头数(cabezas/heads/head/sacrificio/bovinos…)，可选胴体重(carcass/peso…)。其余列自动忽略。
注意：现有 `mexico_slaughter` 仅为占位种子，真实刷新会按 (date,state,species,category,source)
唯一键 upsert，不会重复。

重构（审计 #9）：统一流程已抽取至 shared/country_adapter_base.BaseCountryAdapter，
本模块仅保留 schema（DDL，作为数据最透明地留在此处）+ CountryAdapterConfig 配置
+ 顶层瘦包装函数。行为与原实现逐字节等价。
"""

from __future__ import annotations

import logging
import os

from backend.src.apps.crawler.cattle_global.infrastructure.shared.country_adapter_base import (
    BaseCountryAdapter,
    CountryAdapterConfig,
)

logger = logging.getLogger(__name__)

# ━━ DDL（schema 是数据，留在各国文件最透明）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_MEXICO_SLAUGHTER_DDL: str = """
CREATE TABLE IF NOT EXISTS mexico_slaughter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT '',
    species TEXT NOT NULL DEFAULT 'Cattle',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    carcass_weight_kg REAL,
    unit TEXT NOT NULL DEFAULT 'HEAD',
    source TEXT NOT NULL DEFAULT 'FAOSTAT',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, state, species, category, source)
)
"""

_MEXICO_EXPORTS_DDL: str = """
CREATE TABLE IF NOT EXISTS mexico_exports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    destination TEXT NOT NULL,
    product TEXT NOT NULL DEFAULT 'Beef',
    value_usd REAL,
    quantity_kg REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, destination, product)
)
"""

_CONFIG = CountryAdapterConfig(
    module_name="mexico_senasica",
    log_module_prefix="Mexico SENASICA",
    country_name="Mexico",
    source_label="SIAP",
    slaughter_ddl=_MEXICO_SLAUGHTER_DDL,
    exports_ddl=_MEXICO_EXPORTS_DDL,
    slaughter_table="mexico_slaughter",
    exports_table="mexico_exports",
    geo_column="state",
    env_url_var="MEXICO_SIAP_DATA_URL",
    candidate_urls=[
        "https://www.gob.mx/siap/articulos/cierre-pecuario",
        "https://www.gob.mx/siap/articulos/produccion-pecuaria-bovinos",
    ],
    reporter_m49=484,
    fallback_message="本土源(SIAP)暂无可解析数据 + Comtrade 无记录（如实 0 行，不臆造）",
)

_ADAPTER = BaseCountryAdapter(_CONFIG, logger=logging.getLogger(__name__))


async def fetch_mexico(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从墨西哥公开数据源拉取牛产业数据。

    - 设置 ``MEXICO_SIAP_LIVE=1`` 时走 SIAP 实时 xajax 抓取（覆盖本地文件路径）。
    - 否则委托共享基类，读 ``MEXICO_SIAP_DATA_URL`` / ``MEXICO_SIAP_DATA_DIR`` 本地文件（gated）。
    """
    if os.environ.get("MEXICO_SIAP_LIVE", "").strip().lower() in ("1", "true", "yes", "on"):
        from .mexico_siap_scraper import fetch_mexico_siap_live

        ins, upd, skp, err = await fetch_mexico_siap_live(source_db_path, full_refresh)
        return {"inserted": ins, "updated": upd, "skipped": skp, "errors": err}
    return await _ADAPTER.fetch(source_db_path, full_refresh)


# UN Comtrade 辅助逻辑已迁移至 infrastructure/shared/comtrade_exports.py
# （exports 表改从 cattle_comtrade.db.comtrade_trade_by_partner 投影，避免重复打 API）
