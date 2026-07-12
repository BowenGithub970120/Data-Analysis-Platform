"""中国牛肉供需平衡表 — USDA PSD 数据适配桥。

从 psd_raw 表读取 CH (中国) 的 USDA PSD 数据:
- Beef and Veal (0111000): Imports/Exports 字段
- Animal Numbers, Cattle (0011000): 期初存栏/新生犊牛/屠宰/损失量等 6 个字段

以优雅降级的方式覆盖 YearInput 中的对应字段。

设计原则:
- 不修改 china_beef_calculator.py (公式引擎零改动)
- 不修改 china_beef_inputs.py 中的 BASE_INPUTS 硬编码字典
- 返回深拷贝，确保线程安全和幂等性
- USDA 数据不可用时优雅降级到纯硬编码
"""

from __future__ import annotations

import logging
from typing import Any

from backend.src.apps.crawler.cattle_global.infrastructure.db.global_psd_repository import (
    GlobalPsdRepository,
)

logger = logging.getLogger(__name__)

# ━━━ 常量 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# USDA Beef and Veal 中需要提取的 attribute_label 列表
USDA_TARGET_ATTRIBUTES: list[str] = [
    "Imports",
    "Exports",
    "Total Domestic Consumption",
]

# USDA attribute_label → YearInput 字段名映射
ATTRIBUTE_FIELD_MAP: dict[str, str] = {
    "Imports": "进口量",
    "Exports": "出口量",
    "Total Domestic Consumption": "国内消费量",
}

# ━━━ Animal Numbers, Cattle (0011000) 常量 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# USDA Cattle attribute_id → 内部 key 映射
# 参考: https://apps.fas.usda.gov/psdonline/app/index.html#/app/advanceSearch
USDA_CATTLE_ATTR_MAP: dict[int, str] = {
    20: "beg_stocks",  # Total Cattle Beg. Stks → 期初存栏总量
    23: "dairy_cow_beg",  # Dairy Cows Beg. Stocks → 奶用母牛期初
    25: "beef_cow_beg",  # Beef Cows Beg. Stocks → 肉用母牛期初
    28: "calf_crop",  # Production / Calf Crop → 新生犊牛
    117: "total_slaughter",  # Total Slaughter → 总屠宰量合计
    172: "loss",  # Loss → 损失量
}

# 需要从 Cattle 维度提取的 attribute_id 集合（快速查找）
USDA_CATTLE_TARGET_IDS: set[int] = set(USDA_CATTLE_ATTR_MAP.keys())


def load_usda_overrides() -> dict[str, dict[str, float]]:
    """从 psd_raw 读取 CH 的 Imports/Exports/DomesticConsumption。

    通过 GlobalPsdRepository 读取 global_psd.db 中 country_code='CH' 的数据，
    按 market_year 分组，返回以年份字符串为 key 的覆盖字典。

    Returns:
        {
            "2021": {"imports": 3024.0, "exports": 17.0, "domestic_consumption": 10004.0},
            "2022": {"imports": 3501.0, "exports": 20.0, "domestic_consumption": 10681.0},
            ...
        }
        注意：USDA 值单位是千吨，与硬编码单位一致，无需转换。
        如果数据库连接失败或 CH 无数据，返回空 dict。
    """
    overrides: dict[str, dict[str, float]] = {}

    try:
        repo = GlobalPsdRepository()
        raw_records: list[dict[str, Any]] = repo.get_raw_by_country("CH")
    except Exception as exc:
        logger.warning(
            "无法从 psd_raw 读取 CH 的 USDA 数据，回退到全硬编码: %s",
            exc,
        )
        return overrides

    if not raw_records:
        logger.warning("psd_raw 中无 CH 数据，回退到全硬编码")
        return overrides

    # 按 market_year 分组，只提取目标 attribute
    for record in raw_records:
        attr_label: str = record.get("attribute_label", "")
        if attr_label not in USDA_TARGET_ATTRIBUTES:
            continue

        market_year: int = record["market_year"]
        value: float | None = record.get("value")

        if value is None:
            continue

        year_key = str(market_year)
        if year_key not in overrides:
            overrides[year_key] = {}

        # 使用简化的英文 key 作为中间映射
        field_key: str
        if attr_label == "Imports":
            field_key = "imports"
        elif attr_label == "Exports":
            field_key = "exports"
        elif attr_label == "Total Domestic Consumption":
            field_key = "domestic_consumption"
        else:
            continue

        overrides[year_key][field_key] = float(value)

    year_count = len(overrides)
    if year_count > 0:
        logger.info(
            "成功从 USDA PSD 读取 CH 数据：覆盖 %d 个年份 (%s)",
            year_count,
            ", ".join(sorted(overrides.keys())),
        )
    else:
        logger.warning("USDA CH 数据中无目标 attribute (Imports/Exports)，回退到全硬编码")

    return overrides


def load_usda_cattle_overrides() -> dict[str, dict[str, float]]:
    """从 psd_raw 读取 CH 的 Animal Numbers, Cattle (0011000) 数据。

    通过 GlobalPsdRepository 读取 global_psd.db 中
    country_code='CH' + commodity_code='0011000' 的数据，
    按 attribute_id 映射到对应的 YearInput 字段。

    USDA attribute_id → 内部 key 映射:
        - attr 20 (Total Cattle Beg. Stks) → beg_stocks
        - attr 23 (Dairy Cows Beg. Stocks) → dairy_cow_beg
        - attr 25 (Beef Cows Beg. Stocks) → beef_cow_beg
        - attr 28 (Production / Calf Crop) → calf_crop
        - attr 176 (Total Slaughter) → total_slaughter
        - attr 172 (Loss) → loss (损失量，USDA 直接提供)

    Returns:
        {
            "2021": {
                "beg_stocks": 95621.0, "dairy_cow_beg": 13900.0,
                "beef_cow_beg": 53400.0, "calf_crop": 51725.0,
                "total_slaughter": 100800.0, "loss": 1250.0,
            },
            ...
        }
        如果数据库连接失败或 CH 无 Cattle 数据，返回空 dict。
    """
    overrides: dict[str, dict[str, float]] = {}

    try:
        repo = GlobalPsdRepository()
        raw_records: list[dict[str, Any]] = repo.get_raw_by_country("CH", commodity_code="0011000")
    except Exception as exc:
        logger.warning(
            "无法从 psd_raw 读取 CH 的 USDA Cattle (0011000) 数据，回退到硬编码: %s",
            exc,
        )
        return overrides

    if not raw_records:
        logger.warning("psd_raw 中无 CH 的 Cattle (0011000) 数据，回退到硬编码")
        return overrides

    # 按 market_year 分组，提取目标 attribute_id
    for record in raw_records:
        attr_id: int | None = record.get("attribute_id")
        if attr_id is None or attr_id not in USDA_CATTLE_TARGET_IDS:
            continue

        market_year: int = record["market_year"]
        value: float | None = record.get("value")

        if value is None:
            continue

        year_key = str(market_year)
        if year_key not in overrides:
            overrides[year_key] = {}

        field_key: str = USDA_CATTLE_ATTR_MAP[attr_id]
        overrides[year_key][field_key] = float(value)

    year_count = len(overrides)
    if year_count > 0:
        logger.info(
            "成功从 USDA PSD 读取 CH Cattle 数据：覆盖 %d 个年份 (%s)",
            year_count,
            ", ".join(sorted(overrides.keys())),
        )
    else:
        logger.warning("USDA CH Cattle 数据中无目标 attribute_id，回退到硬编码")

    return overrides


def get_cattle_attr_for_year(
    usda_cattle_all: dict[str, dict[str, float]],
    year: str,
    attr_id: int,
) -> float | None:
    """按年份从 USDA Cattle 数据中提取单个 attribute 值。

    用于跨年份查询，例如"下一年 USDA attr_23"。
    处理年份后缀 "E"（如 "2025E" → 匹配 USDA 纯数字 "2025"）。

    Args:
        usda_cattle_all: load_usda_cattle_overrides() 返回的完整字典，
            格式为 {"2021": {"beg_stocks": ..., "dairy_cow_beg": ...}, ...}
        year: 目标年份字符串，支持 "E" 后缀（如 "2025E"）
        attr_id: USDA attribute_id（如 23=Dairy Cows Beg. Stocks）

    Returns:
        float 值，如果年份或 attr_id 不存在则返回 None

    Examples:
        >>> usda = load_usda_cattle_overrides()
        >>> # 获取 2025 年的奶用母牛期初存栏 (attr_23)
        >>> get_cattle_attr_for_year(usda, "2025", 23)
        13000.0
        >>> # 也支持带 "E" 后缀的年份
        >>> get_cattle_attr_for_year(usda, "2025E", 23)
        13000.0
        >>> # 查询不存在的年份
        >>> get_cattle_attr_for_year(usda, "2027", 23) is None
        True
    """
    if attr_id not in USDA_CATTLE_ATTR_MAP:
        return None

    field_key: str = USDA_CATTLE_ATTR_MAP[attr_id]

    # 去掉年份后缀 "E" 以匹配 USDA 数据（USDA 年份为纯数字）
    numeric_year: str = year.rstrip("E")

    year_data: dict[str, float] | None = usda_cattle_all.get(numeric_year)
    if year_data is None:
        return None

    return year_data.get(field_key)
