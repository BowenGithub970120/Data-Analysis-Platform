"""供需平衡表计算引擎(2026-07-11 迁移自 C:\\Users\\Scarcity\\Desktop\\beef_balance_sheet\\)

核心功能:
  1. filter_records         多条件筛选
  2. aggregate_by_country   按国家分组
  3. aggregate_by_year      按年份分组
  4. global_summary         指定年份全球(所选国家合计)供需摘要
  5. derive_indicators      派生指标(自给率/进口依存度/出口占比/库存消费比)
  6. validate_balance       供需恒等式校验
  7. compute_yoy            YoY 同比变化率
"""

from __future__ import annotations

from backend.src.apps.crawler.cattle_global.infrastructure.services.balance_sheet.models import (
    BalanceSheetRecord,
)


def filter_records(
    records: list[BalanceSheetRecord],
    country: str | None = None,
    countries: list[str] | None = None,
    year: int | None = None,
    years: list[int] | None = None,
) -> list[BalanceSheetRecord]:
    """多条件筛选记录。

    Args:
        records: 全部供需记录列表
        country/countries: 单/多国家过滤
        year/years: 单/多年份过滤

    Returns:
        满足所有条件的记录列表
    """
    result = records

    target_countries: list[str] | None = None
    if country:
        target_countries = [country]
    if countries:
        target_countries = countries
    if target_countries:
        result = [r for r in result if r.country in target_countries]

    target_years: list[int] | None = None
    if year is not None:
        target_years = [year]
    if years:
        target_years = years
    if target_years:
        result = [r for r in result if r.year in target_years]

    return result


def aggregate_by_country(
    records: list[BalanceSheetRecord],
) -> dict[str, list[BalanceSheetRecord]]:
    """按国家分组(每个国家内的记录按年升序)"""
    groups: dict[str, list[BalanceSheetRecord]] = {}
    for r in records:
        groups.setdefault(r.country, []).append(r)
    for v in groups.values():
        v.sort(key=lambda x: x.year)
    return dict(sorted(groups.items()))


def aggregate_by_year(records: list[BalanceSheetRecord]) -> dict[int, list[BalanceSheetRecord]]:
    """按年份分组"""
    groups: dict[int, list[BalanceSheetRecord]] = {}
    for r in records:
        groups.setdefault(r.year, []).append(r)
    return dict(sorted(groups.items()))


def global_summary(records: list[BalanceSheetRecord], year: int) -> dict:
    """指定年份的全球(所选国家合计)供需摘要。

    Returns:
        包含合计产量/进口/消费/出口/总供给/总需求/期末库存的字典。
    """
    yr_records = [r for r in records if r.year == year]
    return {
        "year": year,
        "country_count": len(yr_records),
        "sum_production": round(sum(r.production for r in yr_records), 1),
        "sum_imports": round(sum(r.imports for r in yr_records), 1),
        "sum_total_supply": round(sum(r.total_supply for r in yr_records), 1),
        "sum_domestic_consumption": round(sum(r.domestic_consumption for r in yr_records), 1),
        "sum_exports": round(sum(r.exports for r in yr_records), 1),
        "sum_total_demand": round(sum(r.total_demand for r in yr_records), 1),
        "sum_ending_stocks": round(sum(r.ending_stocks for r in yr_records), 1),
    }


def derive_indicators(records: list[BalanceSheetRecord]) -> list[dict]:
    """为每条记录计算派生指标。

    派生指标:
        - 自给率(%): production / domestic_consumption × 100
        - 进口依存度(%): imports / total_supply × 100
        - 出口占比(%): exports / production × 100
        - 库存消费比(%): ending_stocks / domestic_consumption × 100

    Returns:
        包含原始字段 + 派生指标的字典列表
    """
    result: list[dict] = []
    for r in records:
        d = r.to_dict()
        d["self_sufficiency"] = round(r.production / r.domestic_consumption * 100, 1) if r.domestic_consumption else 0
        d["import_dependency"] = round(r.imports / r.total_supply * 100, 1) if r.total_supply else 0
        d["export_ratio"] = round(r.exports / r.production * 100, 1) if r.production else 0
        d["stock_to_consumption"] = (
            round(r.ending_stocks / r.domestic_consumption * 100, 1) if r.domestic_consumption else 0
        )
        result.append(d)
    return result


def validate_balance(record: BalanceSheetRecord) -> dict:
    """验证单条记录的供需恒等式是否成立(允许 0.5 千吨误差)。

    恒等式:
        total_supply   = production + beginning_stocks + imports
        total_demand   = domestic_consumption + exports
        ending_stocks  = total_supply - total_demand

    Returns:
        {country, year, valid, supply_diff, demand_diff, stock_diff}
    """
    calc_supply = record.production + record.beginning_stocks + record.imports
    calc_demand = record.domestic_consumption + record.exports
    calc_stock = calc_supply - calc_demand

    return {
        "country": record.country,
        "year": record.year,
        "valid": (
            abs(calc_supply - record.total_supply) < 0.5
            and abs(calc_demand - record.total_demand) < 0.5
            and abs(calc_stock - record.ending_stocks) < 0.5
        ),
        "supply_diff": round(calc_supply - record.total_supply, 2),
        "demand_diff": round(calc_demand - record.total_demand, 2),
        "stock_diff": round(calc_stock - record.ending_stocks, 2),
    }


def compute_yoy(
    records: list[BalanceSheetRecord],
    fields: list[str] | None = None,
) -> list[dict]:
    """为每条记录计算 yoy% (同比变化率)。

    公式: yoy% = (cur - prev) / |prev| × 100
    首年无上年数据 → yoy = None

    Args:
        records: 牛肉供需记录列表
        fields: 需计算 yoy 的字段名列表。默认对全部数值字段。

    Returns:
        原始字段 + 各项 _yoy(%) 的字典列表
    """
    if fields is None:
        fields = [
            "production",
            "imports",
            "beginning_stocks",
            "total_supply",
            "domestic_consumption",
            "exports",
            "total_demand",
            "ending_stocks",
        ]

    index: dict[tuple[str, int], BalanceSheetRecord] = {}
    for r in records:
        index[(r.country, r.year)] = r

    result: list[dict] = []
    for r in records:
        d = r.to_dict()
        prev = index.get((r.country, r.year - 1))
        for field_name in fields:
            cur_val = getattr(r, field_name, 0)
            prev_val = getattr(prev, field_name, 0) if prev else 0
            if prev_val and prev_val != 0:
                d[f"{field_name}_yoy"] = round((cur_val - prev_val) / abs(prev_val) * 100, 1)
            else:
                d[f"{field_name}_yoy"] = None
        result.append(d)
    return result
