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

# ── 既有注册表（保留作底层实现引用，不在此重复定义）────────────────────────
from backend.src.apps.crawler.cattle_global.infrastructure.collectors import (  # noqa: F401
    COLLECTOR_REGISTRY,
)
from backend.src.apps.crawler.cattle_global.scripts.freshness_scan import (  # noqa: F401
    CORE_TABLES,
    THRESHOLDS,
)
from backend.src.shared.core.config import settings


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
        "real_upstream": "AU MLA NLRS/yardings 报告 — 源活跃，2026-09-04 重采后 report5/6/10 已追平上游至 2026-08-26，report3(季度) 至 2026-06-01（2026-08-27 用户指正：原 DISCONTINUED 误判，数据未停发）",
        "status": SourceStatus.ACTIVE,
        "parent": "australia",
    },
    "mars": {"real_upstream": "USDA MARS (Crop Explorer) 公报 CSV", "parent": "usa"},
    "mexico": {
        "real_upstream": "UN Comtrade 牛肉贸易流(经 cattle_comtrade.db 投影, 已验证真实)→mexico_exports；mexico_slaughter 真实来源 SIAP cierre_pecuario(设 MEXICO_SIAP_LIVE=1 走 xajax 逆向实时抓取, 或 MEXICO_SIAP_DATA_URL/DIR 本地文件). 2026-09-10 修复：此前误判 SIAP 不可达(实为旧 DDL 4 列 UNIQUE 与 INSERT 5 列 ON CONFLICT 不匹配导致全部写入失败)；现已在抓取器内自修复 5 列唯一索引 uq_mexico_slaughter_full，经代理(PROXY_HTTP, 同 StatCan/yfinance)实测 2012–2025 全量年度牛屠宰真实数据均可获取并入库(source='SIAP', 14 行)。历史 source='FAOSTAT' 占位行已清理(DELETE WHERE source='FAOSTAT')。注意: 运行 fetch mexico 须设 MEXICO_SIAP_LIVE=1 且代理可用, 否则走本地文件 gated 路径(无数据则如实 0 行)",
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
        # 2026-09-09 重构：由 SKIPPED 改为 ACTIVE + 内部 GATED 脚手架（双路径）。
        # 韩国本土源(한우)真实获取路径：
        #   1) KOSIS OpenAPI（韩国统计厅, 真实 REST, 需免费 KOSIS_API_KEY）——
        #      fetch_korea_hanwoo_kosis() 直连 JSON 入库 korea_hanwoo(source='KOSIS')；
        #   2) 本地 CSV/XLSX 降级(KOREA_KREI_DATA_URL/DIR) → source='KREI/KOSIS'。
        # 二者均未配置 → korea_hanwoo 保持空(0 行)，fetch_korea 以 success=True 干净 GATED
        # 跳过，不臆造、不污染 fetch-all。进口走 UN Comtrade 规范路径(真实)。
        # 当前状态：korea_hanwoo 仍为空，待用户提供 KOSIS_API_KEY(及确认 tblId)后自动填充。
        "real_upstream": "韩国 KOSIS OpenAPI(한우 도축/시세, 需 KOSIS_API_KEY, gated) + KREI/KAMIS 本地 CSV/XLSX 降级 + UN Comtrade 牛肉进口(真实)",
        "status": SourceStatus.ACTIVE,
        "owned_tables": ["korea_hanwoo", "korea_imports"],
    },
    "pasture_weather": {"real_upstream": "NOAA / OpenWeather 牧场天气 API", "parent": "climate"},
    "pasture_pdsi": {"real_upstream": "NOAA PDSI 干旱指数 API", "parent": "climate"},
    "pasture_spei": {
        "real_upstream": "由 pasture_weather_monthly 真实天气经 Thornthwaite 计算的 SPEI-01 派生干旱指数 (非原始 API)",
        "parent": "climate",
    },
    "pasture_soil_moisture": {
        "real_upstream": "NASA POWER GWETPROF 剖面土壤湿度 (牧区, 真实, 非 NDVI)",
        "parent": "climate",
    },
    "pasture_weather_125": {"real_upstream": "NOAA 牧场天气 1.25° 网格 API", "parent": "climate"},
    "paraguay": {
        "real_upstream": "UN Comtrade 牛肉贸易流(经 cattle_comtrade.db 投影, 已验证真实)→paraguay_exports；paraguay_slaughter 真实来源 SENACSA(Google Sheets, 76 行 2020-01~2026-04, 已接入真实). 原 FAOSTAT 占位(2018-2019, 24 行)已于 2026-09-09 按治理要求删除",
        "status": SourceStatus.ACTIVE,
        "owned_tables": ["paraguay_slaughter", "paraguay_exports"],
    },
    "cftc_cot": {"real_upstream": "US CFTC Commitment of Traders CSV", "parent": "usa"},
    "nass_pasture_crop": {"real_upstream": "USDA NASS 牧场/作物进度 CSV", "parent": "usa"},
    "nass_pasture_condition": {"real_upstream": "USDA NASS 牧场状况 CSV", "parent": "usa"},
    "cold_storage": {"real_upstream": "USDA NASS 冷库存储 CSV", "parent": "usa"},
    "ers_feed_grains": {"real_upstream": "USDA ERS 饲料谷物 CSV", "parent": "usa"},
    "ers_livestock_outlook": {"real_upstream": "USDA ERS 畜牧展望 CSV", "parent": "usa"},
    "nass_cattle_inventory": {"real_upstream": "USDA NASS 牛存栏 CSV", "parent": "usa"},
    "us_drought": {"real_upstream": "US Drought Monitor CSV", "parent": "usa"},
    "wasde": {"real_upstream": "USDA WASDE 报告 CSV", "parent": "usa"},
    "wb_pink_sheet": {"real_upstream": "世界银行 Pink Sheet 商品价格 CSV"},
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
        # 状态以补编显式声明为准（4 国=待接本土源 / grace=陈旧）。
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
