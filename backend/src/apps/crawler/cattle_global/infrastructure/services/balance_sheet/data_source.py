"""平衡表数据源 (2026-07-11 重构, 2026-07-15 修复期初库存)。

新数据流(2026-07-11):
  独立 SQLite DB (global_psd.db)  ←  UsdaPsdPuller
       ↓
  GlobalPsdRepository.get_raw_by_country(iso)
       ↓
  本模块: pivot + 补 beginning_stocks (USDA直接提供优先, 否则rolling)
       ↓
  List[BeefBalanceRecord] (派生指标/YoY 由前端 calculator 实时计算)

设计原则:
  - 后端只保存 + 返回原始数据
  - 前端实时计算派生指标(自给率/进口依存/出口占比/库存消费比)+ YoY + 恒等式校验
  - 拉取与读取解耦: 拉取走 UsdaPsdPuller, 读取走 GlobalPsdRepository

beginning_stocks 处理策略(USDA PS&D 牛肉0111000 提供 attr 125 Beginning Stocks):
  - 优先级1: USDA PS&D 直接提供的 Beginning Stocks (attribute_id=125)
  - 优先级2: ending_stocks[t-1] 滚动推算
  - 优先级3: 0 (首年且无 USDA 数据)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from ...db.global_psd_repository import GlobalPsdRepository
from .models import BalanceSheet, BalanceSheetRecord, Country, DataSource

logger = logging.getLogger(__name__)

# 关注的 5 个 attribute_label(USDA PS&D 英文名)
# 牛肉(0111000): attr 125 = Total Domestic Consumption (USDA 标准消费量 = Beg+Prod+Imp-Exp-End)
#                attr 86 = Total Supply (Gross) = Production + Imports (粗供给,不含库存调整)
FIVE_CORE_LABELS: dict[str, str] = {
    "production": "Production",
    "imports": "Imports",
    "exports": "Exports",
    "domesticConsumption": "Total Domestic Consumption",
    "endingStocks": "Ending Stocks",
    "beginningStocks": "Beginning Stocks",
}

# 兼容旧 label 的回退匹配
_FIVE_CORE_LABELS_VALUES: set[str] = {
    "Production",
    "Imports",
    "Exports",
    "Total Domestic Consumption",
    "Domestic Consumption",
    "Ending Stocks",
    "Beginning Stocks",
}


@dataclass
class BeefBalanceRecord:
    """单国单年的牛肉供需平衡表(只含核心 5 字段,不含派生指标)。

    字段(千吨 CWE):
        year                年份
        production          产量
        imports             进口量
        beginning_stocks    期初库存(USDA直接提供优先,否则滚动推算)
        ending_stocks       期末库存
        domestic_consumption 国内消费量
        exports             出口量
        source              数据来源
        notes               备注
        is_forecast         是否预测年份(>= FORECAST_START_YEAR 时为 True)
    """

    year: int
    production: float
    imports: float
    beginning_stocks: float
    ending_stocks: float
    domestic_consumption: float
    exports: float
    source: str
    notes: str | None = None
    is_forecast: bool = False

    def to_dict(self) -> dict:
        """转 dict(字段名与前端 BeefBalanceRecord 类型一致)。"""
        return {
            "year": self.year,
            "production": self.production,
            "imports": self.imports,
            "beginning_stocks": self.beginning_stocks,
            "ending_stocks": self.ending_stocks,
            "domestic_consumption": self.domestic_consumption,
            "exports": self.exports,
            "source": self.source,
            "notes": self.notes,
            "is_forecast": self.is_forecast,
        }


def build_raw_balance_sheet_from_db(
    iso_code: str,
    commodity_code: str = "0111000",
) -> list[BeefBalanceRecord]:
    """从独立 DB 读取某国某商品全部原始记录,组装为 BeefBalanceRecord 列表。

    Args:
        iso_code: ISO 2-letter 国家代码 (US/BR/AR/UY/AU/NZ/EU/IN/MX/RU)
        commodity_code: USDA PS&D 商品代码(默认 0111000=牛肉, 0011000=活牛)

    Returns:
        list[BeefBalanceRecord] (按年份升序,空列表 = DB 无数据或国家未知)
    """
    iso = iso_code.upper()
    repo = GlobalPsdRepository()
    raw_rows = repo.get_raw_by_country(iso, commodity_code=commodity_code)

    if not raw_rows:
        logger.info("BalanceSheet: no raw data in DB for %s", iso)
        return []

    # 1. 按年 + 6 核心指标 拼装 dict
    by_year: dict[int, dict[str, float | None]] = {}
    by_year_forecast: dict[int, bool] = {}
    for row in raw_rows:
        label = row["attribute_label"]
        if label not in _FIVE_CORE_LABELS_VALUES:
            continue  # 跳过无关 attribute(非6核心指标)
        year = row["market_year"]
        by_year.setdefault(year, {})
        by_year[year][label] = row["value"]
        # 透传 is_forecast(同一个 year 的所有 attribute 都来自同一年度,is_forecast 相同)
        if year not in by_year_forecast:
            by_year_forecast[year] = bool(row.get("is_forecast", 0))

    if not by_year:
        return []

    # 2. 按年份升序,补 beginning_stocks(USDA直接提供优先,否则rolling)
    records: list[BeefBalanceRecord] = []
    prev_ending: float | None = None
    sorted_years = sorted(by_year.keys())

    for year in sorted_years:
        metrics = by_year[year]
        production = _safe(metrics.get("Production"))
        imports = _safe(metrics.get("Imports"))
        # 兼容 "Total Domestic Consumption" 和 "Domestic Consumption" 两种 label
        consumption = _safe(metrics.get("Total Domestic Consumption") or metrics.get("Domestic Consumption"))
        exports = _safe(metrics.get("Exports"))
        ending = _safe(metrics.get("Ending Stocks"))
        usda_beginning = _safe(metrics.get("Beginning Stocks"))  # USDA 直接提供的期初库存(attr 125)

        # 期初库存优先级: USDA直接提供 > 滚动推算 > 0
        if usda_beginning is not None:
            beginning = usda_beginning
            notes = "期初库存=USDA PS&D 直接提供(Beginning Stocks)"
        elif prev_ending is not None:
            beginning = prev_ending
            notes = "期初库存=上年期末库存滚动推算(USDA 未提供 Beginning Stocks)"
        else:
            beginning = 0.0
            notes = "首年无期初库存数据(USDA 未提供 Beginning Stocks,标 0)"

        records.append(
            BeefBalanceRecord(
                year=year,
                production=production or 0.0,
                imports=imports or 0.0,
                beginning_stocks=beginning,
                ending_stocks=ending or 0.0,
                domestic_consumption=consumption or 0.0,
                exports=exports or 0.0,
                source=DataSource.USDA_PSD.value,
                notes=notes,
                is_forecast=by_year_forecast.get(year, False),
            )
        )
        prev_ending = ending if ending is not None else prev_ending

    logger.info(
        "BalanceSheet: built %d raw records for %s from DB (years %d-%d)",
        len(records),
        iso,
        sorted_years[0],
        sorted_years[-1],
    )
    return records


def build_balance_sheet_from_psd(iso_code: str) -> BalanceSheet:
    """兼容旧 API: 返回 BalanceSheet 容器(包含完整 BalanceSheetRecord 列表,带总供给/总需求/ending_stocks)。

    内部调 build_raw_balance_sheet_from_db,再加 compute_balance()。

    Args:
        iso_code: ISO 2-letter 国家代码

    Returns:
        BalanceSheet(records 可能为空,优雅降级)
    """
    iso = iso_code.upper()
    try:
        country_enum = ISO_TO_COUNTRY[iso]
        country_name = country_enum.value
    except KeyError:
        logger.warning("BalanceSheet: unknown ISO code '%s'", iso)
        return BalanceSheet(country=iso, records=[])

    raw_records = build_raw_balance_sheet_from_db(iso)
    sheet = BalanceSheet(country=country_name, records=[])
    for raw in raw_records:
        rec = BalanceSheetRecord(
            country=country_name,
            year=raw.year,
            production=raw.production,
            imports=raw.imports,
            beginning_stocks=raw.beginning_stocks,
            domestic_consumption=raw.domestic_consumption,
            exports=raw.exports,
            source=raw.source,
            notes=raw.notes,
        )
        rec.compute_balance()
        # 信任 USDA 真实 ending_stocks(可能与 computed 略差)
        rec.ending_stocks = raw.ending_stocks
        sheet.add_record(rec)
    return sheet


def _safe(v: float | int | None) -> float | None:
    """转 float,None → None。"""
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# 本地别名(避免循环引用 models)
ISO_TO_COUNTRY: dict[str, Country] = {
    "US": Country.USA,
    "BR": Country.BRAZIL,
    "AR": Country.ARGENTINA,
    "UY": Country.URUGUAY,
    "AU": Country.AUSTRALIA,
    "NZ": Country.NEW_ZEALAND,
    "EU": Country.EU,
    "IN": Country.INDIA,
    "MX": Country.MEXICO,
    "RU": Country.RUSSIA,
}
