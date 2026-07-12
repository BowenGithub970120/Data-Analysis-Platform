"""活牛供需平衡表数据源。

活牛(Cattle and Calves, 0011000)的供需平衡表结构与牛肉完全不同：
  - 牛肉用5字段(产量/进口/出口/消费/期末库存)
  - 活牛用12+字段(期初/存栏/新生/进口/出口/屠宰/屠宰细分/损失/期末)

USDA PS&D活牛attribute_id映射（基于 USDA GAIN Report BR2024-0023 反推验证）：
  20:  Total Cattle Beg. Stocks (期初库存)
  23:  Dairy Cows Beg. Stocks (奶牛-母牛)
  25:  Beef Cows Beg. Stocks (肉牛-母牛)
  28:  Production (Calf Crop) (新生牛犊)
  57:  Total Imports (进口量)
  86:  Total Supply (总供应量)
  88:  Total Exports (出口量)
  117: Total Slaughter (屠宰量合计)
  118: Cow Slaughter (母牛屠宰)
  122: Calf Slaughter (小牛屠宰)
  172: Loss and Residual (损失量)
  176: Ending Inventories (期末库存)
  178: Total Distribution (总分配量)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from ...db.global_psd_repository import GlobalPsdRepository

logger = logging.getLogger(__name__)

# 活牛attribute_id → 内部key映射
# 注意: 此处的attr_id映射需要与 usda_psd.py 中 _CATTLE_ATTRIBUTE_MAP 保持一致
CATTLE_ATTRIBUTE_MAP: dict[int, str] = {
    20: "beginning_stocks",  # Total Cattle Beg. Stocks
    23: "animal_numbers",  # Dairy Cows Beg. Stocks (存栏量-奶牛)
    25: "beef_cows",  # Beef Cows Beg. Stocks (存栏量-肉牛)
    28: "production",  # Production (Calf Crop) (新生牛犊)
    57: "imports",  # Total Imports (进口量)
    86: "total_supply",  # Total Supply (总供应量)
    88: "exports",  # Total Exports (出口量)
    117: "slaughter_total",  # Total Slaughter (屠宰量合计)
    118: "cow_slaughter",  # Cow Slaughter (母牛屠宰)
    122: "calf_slaughter",  # Calf Slaughter (小牛屠宰)
    172: "losses",  # Loss and Residual (损失量)
    176: "ending_stocks",  # Ending Inventories (期末库存)
    178: "total_distribution",  # Total Distribution (总分配量)
}

# 前端展示的行顺序
CATTLE_ROW_ORDER = [
    "beginning_stocks",
    "animal_numbers",
    "beef_cows",
    "production",
    "imports",
    "total_supply",  # 计算值: 期初 + 新生 + 进口
    "exports",
    "slaughter_total",
    "cow_slaughter",
    "calf_slaughter",
    "losses",
    "ending_stocks",
    "total_distribution",  # USDA校验值
]


@dataclass
class CattleBalanceRecord:
    """单国单年的活牛供需平衡表。

    单位: 千头 (1000 Head)
    """

    year: int
    beginning_stocks: float  # 期初库存 (Total Cattle Beg. Stocks)
    animal_numbers: float  # 奶牛存栏 (Dairy Cows Beg. Stocks)
    beef_cows: float  # 肉牛存栏 (Beef Cows Beg. Stocks)
    production: float  # 新生牛犊 (Production/Calf Crop)
    imports: float  # 进口量 (Total Imports)
    total_supply: float  # 总供应量 (Total Supply)
    exports: float  # 出口量 (Total Exports)
    slaughter_total: float  # 屠宰量合计 (Total Slaughter)
    cow_slaughter: float  # 母牛屠宰 (Cow Slaughter)
    calf_slaughter: float  # 小牛屠宰 (Calf Slaughter)
    losses: float  # 损失量 (Loss and Residual)
    ending_stocks: float  # 期末库存 (Ending Inventories)
    total_distribution: float  # 总分配量 (Total Distribution)
    is_forecast: bool = False

    def to_dict(self) -> dict:
        return {
            "year": self.year,
            "beginning_stocks": self.beginning_stocks,
            "animal_numbers": self.animal_numbers,
            "beef_cows": self.beef_cows,
            "production": self.production,
            "imports": self.imports,
            "total_supply": self.total_supply,
            "exports": self.exports,
            "slaughter_total": self.slaughter_total,
            "cow_slaughter": self.cow_slaughter,
            "calf_slaughter": self.calf_slaughter,
            "losses": self.losses,
            "ending_stocks": self.ending_stocks,
            "total_distribution": self.total_distribution,
            "is_forecast": self.is_forecast,
        }


def build_cattle_balance_sheet_from_db(iso_code: str) -> list[CattleBalanceRecord]:
    """从独立DB读取某国活牛(0011000)全部原始记录,组装为CattleBalanceRecord列表。

    Args:
        iso_code: ISO 2-letter 国家代码

    Returns:
        list[CattleBalanceRecord] (按年份升序,空列表 = DB无数据)
    """
    iso = iso_code.upper()
    repo = GlobalPsdRepository()
    raw_rows = repo.get_raw_by_country(iso, commodity_code="0011000")

    if not raw_rows:
        logger.info("CattleBalanceSheet: no raw data for %s (0011000)", iso)
        return []

    # 按年+attribute_id拼装
    by_year: dict[int, dict[str, float]] = {}
    by_year_forecast: dict[int, bool] = {}

    for row in raw_rows:
        attr_id = row.get("attribute_id")
        attr_label = row.get("attribute_label", "")

        # 尝试用attribute_id映射，也兼容英文label
        field_name = None
        if attr_id in CATTLE_ATTRIBUTE_MAP:
            field_name = CATTLE_ATTRIBUTE_MAP[attr_id]
        else:
            # 兼容label匹配 (支持新旧两种标签格式)
            label_lower = attr_label.lower()
            label_map = {
                "total cattle beg. stocks": "beginning_stocks",
                "beginning stocks": "beginning_stocks",
                "dairy cows beg. stocks": "animal_numbers",
                "animal numbers": "animal_numbers",
                "beef cows beg. stocks": "beef_cows",
                "yield": "beef_cows",
                "production (calf crop)": "production",
                "production": "production",
                "total imports": "imports",
                "imports": "imports",
                "total supply": "total_supply",
                "total domestic consumption": "total_supply",
                "domestic consumption": "total_supply",
                "total exports": "exports",
                "exports": "exports",
                "total slaughter": "slaughter_total",
                "slaughter": "slaughter_total",
                "cow slaughter": "cow_slaughter",
                "imports for slaughter": "cow_slaughter",
                "calf slaughter": "calf_slaughter",
                "exports for slaughter": "calf_slaughter",
                "loss and residual": "losses",
                "losses": "losses",
                "ending inventories": "ending_stocks",
                "ending stocks": "ending_stocks",
                "total distribution": "total_distribution",
            }
            field_name = label_map.get(label_lower)

        if not field_name:
            continue

        year = row["market_year"]
        by_year.setdefault(year, {})
        value = row["value"]
        by_year[year][field_name] = float(value) if value is not None else 0.0

        if year not in by_year_forecast:
            by_year_forecast[year] = bool(row.get("is_forecast", 0))

    if not by_year:
        return []

    # 按年份升序组装
    records: list[CattleBalanceRecord] = []
    for year in sorted(by_year.keys()):
        m = by_year[year]

        # fallback: 如果 USDA 未提供 total_supply / total_distribution, 用组成项计算
        total_supply = m.get("total_supply", 0.0)
        if total_supply == 0.0:
            total_supply = m.get("beginning_stocks", 0.0) + m.get("production", 0.0) + m.get("imports", 0.0)

        total_distribution = m.get("total_distribution", 0.0)
        if total_distribution == 0.0:
            total_distribution = (
                m.get("exports", 0.0)
                + m.get("slaughter_total", 0.0)
                + m.get("losses", 0.0)
                + m.get("ending_stocks", 0.0)
            )

        records.append(
            CattleBalanceRecord(
                year=year,
                beginning_stocks=m.get("beginning_stocks", 0.0),
                animal_numbers=m.get("animal_numbers", 0.0),
                beef_cows=m.get("beef_cows", 0.0),
                production=m.get("production", 0.0),
                imports=m.get("imports", 0.0),
                total_supply=total_supply,
                exports=m.get("exports", 0.0),
                slaughter_total=m.get("slaughter_total", 0.0),
                cow_slaughter=m.get("cow_slaughter", 0.0),
                calf_slaughter=m.get("calf_slaughter", 0.0),
                losses=m.get("losses", 0.0),
                ending_stocks=m.get("ending_stocks", 0.0),
                total_distribution=total_distribution,
                is_forecast=by_year_forecast.get(year, False),
            )
        )

    logger.info(
        "CattleBalanceSheet: built %d records for %s (years %d-%d)",
        len(records),
        iso,
        sorted(by_year.keys())[0],
        sorted(by_year.keys())[-1],
    )
    return records
