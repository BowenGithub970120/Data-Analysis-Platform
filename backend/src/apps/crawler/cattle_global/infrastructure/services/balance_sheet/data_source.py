"""平衡表数据源(2026-07-11 新增)

将 USDA FAS PS&D 5 指标(Production / Imports / Exports / Domestic
Consumption / Ending Stocks)转换为标准 BalanceSheetRecord 列表。

数据流(全部走 API,无 SQLite/XLSX 中转):
  api.fas.usda.gov/api/psd/  →  usda_psd.fetch_usda_psd_country(iso)
                            →  本模块: pivot + 补 beginning_stocks + 恒等式
                            →  List[BalanceSheetRecord]

beginning_stocks 处理策略(API 不直接提供):
  - t = 0 (最早一年): 无法从 API 获取 → 标 0 + 恒等式 partial check
  - t > 0: beginning_stocks[t] = ending_stocks[t-1] (滚动推算)

派生指标、yoy 同比、恒等式校验在 calculator.py 中。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usda_psd import (
    fetch_usda_psd_country,
    pivot_psd_to_5metrics,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.balance_sheet.models import (
    BalanceSheet,
    BalanceSheetRecord,
    Country,
    DataSource,
)

logger = logging.getLogger(__name__)


def build_balance_sheet_from_psd(
    iso_code: str,
    *,
    is_forecast_from: int | None = None,
) -> BalanceSheet:
    """从 USDA FAS PS&D 拉取一国多年数据,组装为 BalanceSheet。

    Args:
        iso_code: ISO 2-letter 国家代码 (US/BR/AR/UY/AU/NZ/EU/IN/MX/RU)
        is_forecast_from: >= 该年份标为预测值 (None=全为历史值, PS&D 5 指标均为历史口径)

    Returns:
        BalanceSheet(可能为空 records 列表,如果 API 失败/无 key)

    注意:
        - 无 USDA_FAS_API_KEY 时,fetch_usda_psd_country 返回空 DataFrame → records 也空
        - 不抛异常(graceful degradation,前端显示"暂无数据")
    """
    iso = iso_code.upper()
    try:
        country_enum = _resolve_country(iso)
    except KeyError:
        logger.warning("BalanceSheet: unknown ISO code '%s'", iso)
        return BalanceSheet(country=iso, records=[])

    country_name = country_enum.value

    # 1. 拉 PS&D 5 指标多年数据
    df = fetch_usda_psd_country(iso)
    if df.empty:
        logger.info("BalanceSheet: %s (%s) no PSD data, returning empty", country_name, iso)
        return BalanceSheet(country=country_name, records=[])

    pivoted = pivot_psd_to_5metrics(df)
    all_years = sorted({y for metric_data in pivoted.values() for y in metric_data.keys() if y > 0})

    if not all_years:
        return BalanceSheet(country=country_name, records=[])

    # 2. 按年构建 BalanceSheetRecord,补 beginning_stocks (rolling)
    records: list[BalanceSheetRecord] = []
    prev_ending: float | None = None

    for year in all_years:
        production = pivoted["production"].get(year) or 0.0
        imports = pivoted["imports"].get(year) or 0.0
        consumption = pivoted["domesticConsumption"].get(year) or 0.0
        exports = pivoted["exports"].get(year) or 0.0
        ending = pivoted["endingStocks"].get(year) or 0.0

        # Beginning stocks 滚动推算: t=0 标 0(API 无此字段)
        beginning = prev_ending if prev_ending is not None else 0.0

        is_forecast = is_forecast_from is not None and year >= is_forecast_from

        rec = BalanceSheetRecord(
            country=country_name,
            year=year,
            production=round(float(production), 1),
            imports=round(float(imports), 1),
            beginning_stocks=round(float(beginning), 1),
            domestic_consumption=round(float(consumption), 1),
            exports=round(float(exports), 1),
            source=DataSource.USDA_PSD.value,
            notes=(
                "期初库存为上一年度期末库存滚动推算(USDA PS&D 不直接提供);"
                if prev_ending is not None
                else "首年无期初库存数据(USDA PS&D 5 指标不含此字段);"
            ),
            is_forecast=is_forecast,
        )
        rec.compute_balance()

        # 校验: 如果 ending 来自 API 应当与计算一致(允许 0.5 误差)
        if abs(rec.ending_stocks - ending) > 0.5:
            # API ending_stocks 与计算值差异 > 0.5 → 信任 API 值,重写
            logger.debug(
                "BalanceSheet %s %s: API ending_stocks=%.1f, computed=%.1f, using API value",
                country_name,
                year,
                ending,
                rec.ending_stocks,
            )
            rec.ending_stocks = round(float(ending), 1)
            # 反推: 用 API 真实 ending,加上 consumption + exports,得到反向的 supply_diff
            # 保持 current 记录为 API 真实值

        records.append(rec)
        prev_ending = rec.ending_stocks

    logger.info(
        "BalanceSheet: built %d records for %s (%s) from USDA PS&D",
        len(records),
        country_name,
        iso,
    )
    return BalanceSheet(country=country_name, records=records)


def _resolve_country(iso: str) -> Country:
    """ISO 2-letter → Country 枚举"""
    from backend.src.apps.crawler.cattle_global.infrastructure.services.balance_sheet.models import (
        ISO_TO_COUNTRY,
    )

    if iso not in ISO_TO_COUNTRY:
        raise KeyError(iso)
    return ISO_TO_COUNTRY[iso]
