"""Global Cattle 数据源治理目录（SOURCE_CATALOG）—— 单一真相源。

审计根因「无单一真相源 + 无数据治理」的彻底落地（ADR-022/023/024）。

本模块是管道全部 43 个数据源的**唯一权威目录**，整合此前分散在
``_SOURCE_META`` / ``COLLECTOR_REGISTRY`` / ``DB_PATHS`` / ``CORE_TABLES``
四处的信息，并显式记录：

* ``real_upstream`` —— 真实数据来源（机构 / API / 文件），杜绝"假数据源"。
* ``owned_tables``  —— 该源**拥有并写入**的表（源→表所有权，消除共享库掩盖）。
* ``status``        —— ACTIVE / DISCONTINUED / PENDING_LOCAL_SOURCE / STALE / SKIPPED。
* ``lineage``       —— 数据血缘：真实上游 → 采集器 → 落库表。
* ``data_class``    —— raw / normalized / proxy / derived（派生/代理不得冒充 raw）。

硬约束（用户政策 2026-08-27）：管道仅是「从真实数据源获取并入库」。
任何 source 缺真实上游时 ``status`` 必须标 PENDING_LOCAL_SOURCE / DISCONTINUED，
采集器返回 ``success=False``，**严禁**写入样本/备用/合成数据。

本模块为纯配置，无任何网络调用，可被采集器、监控、测试、文档安全导入。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from backend.core.config import settings

# ── 既有注册表（保留作底层实现引用，不在此重复定义）────────────────────────
from backend.src.apps.crawler.cattle_global.infrastructure.collectors import (  # noqa: F401
    COLLECTOR_REGISTRY,
)
from backend.src.apps.crawler.cattle_global.scripts.freshness_scan import (  # noqa: F401
    CORE_TABLES,
    THRESHOLDS,
)


class SourceStatus:
    """数据源治理状态枚举（字符串常量，便于 JSON 序列化）。"""

    ACTIVE = "ACTIVE"  # 真实上游活跃，正常采集
    DISCONTINUED = "DISCONTINUED"  # 真实上游已停发（如 mla 2025-12）
    PENDING_LOCAL_SOURCE = "PENDING_LOCAL_SOURCE"  # 待接真实本土源（如 4 国）
    STALE = "STALE"  # 上游存活但数据陈旧（需重采）
    SKIPPED = "SKIPPED"  # 用户决策主动跳过（如韩国 KOSIS），不尝试采集、不臆造


@dataclass
class SourceSpec:
    """单个数据源的治理规格。"""

    source_id: str
    real_upstream: str
    owner_collector: str
    owned_tables: list[str] = field(default_factory=list)
    freshness_freq: str = "monthly"
    freshness_warn: int = 45
    freshness_crit: int = 75
    status: str = SourceStatus.ACTIVE
    data_class: str = "raw"
    parent: str | None = None  # 子采集器归属的父源（如 nass_cattle_inventory → usa）
    lineage: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.lineage:
            tail = ", ".join(self.owned_tables) or "(见表所有权归属父源)"
            self.lineage = [f"{self.real_upstream} → {self.owner_collector} → {tail}"]


# ── 人工治理补编：真实上游 + 状态 + 父源 ──────────────────────────────────
# 仅承载"人类治理知识"，其余（owned_tables / freshness / owner）由注册表动态推导。
_SUPPLEMENT: dict[str, dict[str, Any]] = {
    "agridata": {"real_upstream": "EU Agridata 牛肉/猪/羊/乳价格 API (agridata.ec.europa.eu)", "parent": "europe"},
    "ams_lmr": {"real_upstream": "USDA AMS Livestock Market Report (LMR) API", "parent": "usa"},
    "argentina": {"real_upstream": "阿根廷 MAGyP + IPCVA CSV 门户"},
    "brazil": {"real_upstream": "巴西 B3 / CEPEA / IBGE / IPEA / SECEX 门户"},
    "usa": {"real_upstream": "USDA NASS / AMS / ERS / CFTC / FAS（多 API 与 CSV）"},
    "australia": {"real_upstream": "澳大利亚 ABS / MLA 畜牧统计 CSV"},
    "canada": {"real_upstream": "加拿大统计局 StatCan CSV"},
    "europe": {"real_upstream": "欧盟 Eurostat 农业与肉类统计 CSV/API"},
    "new_zealand": {"real_upstream": "新西兰 Stats NZ / MPI 畜牧 CSV"},
    "uruguay": {"real_upstream": "乌拉圭 INAC (Instituto Nacional de Carnes) CSV"},
    "uk": {"real_upstream": "英国 DEFRA / AHDB 畜牧统计 CSV"},
    "climate": {"real_upstream": "NOAA / NASA / IRI 气候指数（多 API/CSV）"},
    "comtrade": {"real_upstream": "UN Comtrade 贸易数据 API"},
    "fao": {"real_upstream": "FAOSTAT QCL / Prices / Trade CSV 下载"},
    "fas_gats": {"real_upstream": "USDA FAS GATS / ERS 贸易 API/CSV", "parent": "usa"},
    "fas_psd": {"real_upstream": "USDA FAS PSD (生产/供应/分配) CSV"},
    "mla": {
        "real_upstream": "AU MLA NLRS/yardings 报告 — 源活跃，库内真实数据最新 2026-05（2026-08-27 用户指正：原 DISCONTINUED 误判，数据未停发）",
        "status": SourceStatus.ACTIVE,
        "parent": "australia",
    },
    "mars": {"real_upstream": "USDA MARS (Crop Explorer) 公报 CSV", "parent": "usa"},
    "mexico": {
        "real_upstream": "UN Comtrade 牛肉贸易流(经 cattle_comtrade.db 投影, 已验证真实)→mexico_exports；mexico_slaughter 为占位/种子数据, 待 SIAP/SENASICA 真实抓取(非真实源)",
        "status": SourceStatus.ACTIVE,
        "owned_tables": ["mexico_slaughter", "mexico_exports"],
    },
    "grain_futures": {"real_upstream": "交易所谷物期货 API"},
    "imf_weo": {
        "real_upstream": "IMF World Economic Outlook (WEO) API — 缺 2026 版(2026-04 期)，待重采",
        "status": SourceStatus.STALE,
    },
    "japan_estat": {"real_upstream": "日本 e-Stat / MAFF 官方统计 API"},
    "korea": {
        # 2026-08-27 用户决策：主动跳过韩国 KOSIS/KREI 接入，不臆造任何数据。
        # 标 SKIPPED = 用户决策主动跳过，采集调度识别后不尝试采集（见 base_collector.collect）。
        "real_upstream": "韩国 KREI / KOSIS — 用户决策主动跳过(不接本土源，不臆造数据)",
        "status": SourceStatus.SKIPPED,
    },
    "pasture_weather": {"real_upstream": "NOAA / OpenWeather 牧场天气 API", "parent": "climate"},
    "pasture_pdsi": {"real_upstream": "NOAA PDSI 干旱指数 API", "parent": "climate"},
    "pasture_spei": {"real_upstream": "SPEI 干旱指数 API", "parent": "climate"},
    "pasture_ndvi": {"real_upstream": "MODIS / NASA NDVI API", "parent": "climate"},
    "pasture_weather_125": {"real_upstream": "NOAA 牧场天气 1.25° 网格 API", "parent": "climate"},
    "paraguay": {
        "real_upstream": "UN Comtrade 牛肉贸易流(经 cattle_comtrade.db 投影, 已验证真实)→paraguay_exports；paraguay_slaughter 为占位/种子数据, 待 SENACSA 真实抓取(非真实源)",
        "status": SourceStatus.ACTIVE,
        "owned_tables": ["paraguay_slaughter", "paraguay_exports"],
    },
    "south_africa": {
        "real_upstream": "UN Comtrade 牛肉贸易流(经 cattle_comtrade.db 投影, 已验证真实)→south_africa_exports；south_africa_slaughter 为占位/种子数据, 待 DAFF 真实抓取(非真实源)",
        "status": SourceStatus.ACTIVE,
        "owned_tables": ["south_africa_slaughter", "south_africa_exports"],
    },
    "cftc_cot": {"real_upstream": "US CFTC Commitment of Traders CSV", "parent": "usa"},
    "nass_pasture_crop": {"real_upstream": "USDA NASS 牧场/作物进度 CSV", "parent": "usa"},
    "nass_pasture_condition": {"real_upstream": "USDA NASS 牧场状况 CSV", "parent": "usa"},
    "cold_storage": {"real_upstream": "USDA NASS 冷库存储 CSV", "parent": "usa"},
    "ers_feed_grains": {"real_upstream": "USDA ERS 饲料谷物 CSV", "parent": "usa"},
    "ers_livestock_outlook": {"real_upstream": "USDA ERS 畜牧展望 CSV", "parent": "usa"},
    "nass_cattle_inventory": {"real_upstream": "USDA NASS 牛存栏 CSV", "parent": "usa"},
    "us_drought": {"real_upstream": "US Drought Monitor CSV", "parent": "usa"},
    "oecd": {"real_upstream": "OECD SDMX 肉类消费 API（真实；2026-08-27 起无 fallback 写库）"},
    "wasde": {"real_upstream": "USDA WASDE 报告 CSV", "parent": "usa"},
    "wb_pink_sheet": {"real_upstream": "世界银行 Pink Sheet 商品价格 CSV"},
    "gee_ndvi": {
        "real_upstream": "Google Earth Engine / MODIS NDVI — 源可用，pasture_ndvi 库内真实数据到 2025（2026-08-27 用户指正：原 DISCONTINUED 误判，非死源；采集通道 GEE API 待重建）",
        "status": SourceStatus.ACTIVE,
        "parent": "climate",
    },
    "grace": {
        "real_upstream": "GRACE 卫星 TWS（月度）— 陈旧：GRACE 月解(JPL/GFZ RL06)官方发布滞后 2-3 月，库最新 2026-03，超阈值非源失效",
        "status": SourceStatus.STALE,
        "parent": "climate",
    },
}


def _build_catalog() -> dict[str, SourceSpec]:
    """由 COLLECTOR_REGISTRY + CORE_TABLES + 补编 动态构建目录。"""
    catalog: dict[str, SourceSpec] = {}
    for source_id, collector_cls in COLLECTOR_REGISTRY.items():
        supp = _SUPPLEMENT.get(source_id, {})
        core = CORE_TABLES.get(source_id, [])
        tables = [t for (t, _f) in core]
        freq = core[0][1] if core else "monthly"
        thr = THRESHOLDS.get(freq, THRESHOLDS["monthly"])
        # 状态以补编显式声明为准（4 国=待接本土源 / mla+gee_ndvi=停发 / grace=陈旧）。
        # 注意：freshness_scan.WHITELIST 仅用于新鲜度降级，不直接决定治理状态，
        # 例如 japan_estat 在白名单（production_kg 缺口）但源本身已接入、状态为 ACTIVE。
        status = supp.get("status")
        catalog[source_id] = SourceSpec(
            source_id=source_id,
            real_upstream=supp.get("real_upstream", f"{source_id}（真实上游待补编）"),
            owner_collector=collector_cls.__name__,
            owned_tables=tables,
            freshness_freq=freq,
            freshness_warn=thr["warn"],
            freshness_crit=thr["crit"],
            status=status or SourceStatus.ACTIVE,
            parent=supp.get("parent"),
        )
    return catalog


SOURCE_CATALOG: dict[str, SourceSpec] = _build_catalog()


# ── 查询 API ────────────────────────────────────────────────────────────────
def get_source_spec(source_id: str) -> SourceSpec | None:
    """按 source id 取规格。"""
    return SOURCE_CATALOG.get(source_id)


def tables_owned_by(source_id: str) -> list[str]:
    """该源显式拥有的表（源→表所有权正向查询）。"""
    spec = SOURCE_CATALOG.get(source_id)
    return spec.owned_tables if spec else []


def source_owning_table(table_name: str) -> str | None:
    """反向解析：某表由哪个源拥有（消除共享库掩盖逐源真相）。"""
    for spec in SOURCE_CATALOG.values():
        if table_name in spec.owned_tables:
            return spec.source_id
    return None


def lineage_of(source_id: str) -> list[str]:
    """数据血缘步骤列表。"""
    spec = SOURCE_CATALOG.get(source_id)
    return spec.lineage if spec else []


def target_db_path(source_id: str):
    """该源目标库路径（运行时由 settings.DB_PATHS 解析，单一真相源）。"""
    return settings.DB_PATHS.get(source_id)


def all_sources() -> list[str]:
    """全部已注册源 id（与 COLLECTOR_REGISTRY 一致）。"""
    return list(SOURCE_CATALOG.keys())


def sources_by_status(status: str) -> list[str]:
    """按治理状态筛选源 id。"""
    return [sid for sid, s in SOURCE_CATALOG.items() if s.status == status]
