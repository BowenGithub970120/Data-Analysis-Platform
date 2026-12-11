"""中国牛肉供需平衡表 - 基础输入参数

从 C:\\Users\\Scarcity\\Desktop\\projects\\backend\\services\\beef_inputs.py 迁移 (2026-07-11)
来源:Excel 中提取的非公式单元格(手动输入/分析师估算值)。

硬约束:数据来源必须内化到主项目,数据库路径不能引用外部项目位置。

改造说明 (T02):
- 7 个派生字段改为 0 占位（由 USDA 公式派生或 calculator 计算）
- 新增 4 个派生辅助函数 + apply_forecast_growth()
- get_inputs_with_usda_overrides() 增加 domestic_consumption 覆盖 + 公式派生 + 预测期推导
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_calculator import (
    YearInput,
)

logger = logging.getLogger(__name__)

# ━━━ USDA Cattle 维度 → YearInput 中文字段名映射 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CATTLE_FIELD_MAP: dict[str, str] = {
    "beg_stocks": "期初存栏",
    "dairy_cow_beg": "期初奶用母牛存栏",
    "beef_cow_beg": "期初肉用母牛存栏",
    "calf_crop": "实际新生犊牛量",
    "total_slaughter": "总屠宰量千头",
    "loss": "损失量",
}

# 预测期增长率 → YearInput 中文字段名映射
GROWTH_FIELD_MAP: dict[str, str] = {
    "beg_stocks": "期初存栏",
    "dairy_cow_beg": "期初奶用母牛存栏",
    "beef_cow_beg": "期初肉用母牛存栏",
    "calf_crop": "实际新生犊牛量",
    "total_slaughter": "总屠宰量千头",
    "carcass_weight": "胴体重",
    "loss": "损失量",
    "domestic_consumption": "国内消费量",
}

# 派生字段集合（公式推导或 calculator 计算，硬编码中置零）
_DERIVED_FIELDS: frozenset = frozenset(
    {
        "期初育肥公牛存栏",
        "实际期末奶用母牛存栏",
        "实际期末肉用母牛存栏",
        "实际期末育肥公牛存栏",
        "国内消费量",
        "供需缺口",
        "净损失",
        "总屠宰量千头",
    }
)

BASE_INPUTS: dict[str, YearInput] = {
    "2010": YearInput(
        期初存栏=0,  # USDA Cattle attr_20 覆盖
        期初奶用母牛存栏=0,  # USDA Cattle attr_23 覆盖
        期初肉用母牛存栏=0,  # USDA Cattle attr_25 覆盖
        期初育肥公牛存栏=0,  # 派生: attr_20 - attr_23 - attr_25
        实际新生犊牛量=0,  # USDA Cattle attr_28 覆盖
        损失量=0,  # USDA Cattle attr_172 覆盖
        净损失=0,  # 派生: calculator 计算
        实际期末奶用母牛存栏=0,  # 派生: 下一年 USDA attr_23
        实际期末肉用母牛存栏=0,  # 派生: 下一年 USDA attr_25
        实际期末育肥公牛存栏=0,  # 派生: 下一年 (attr_20 - attr_23 - attr_25)
        总屠宰量千头=0,  # USDA Cattle attr_117 覆盖
        胴体重=144.5,  # 手动: 2021-2024 均值
        进口量=0,  # USDA Beef attr_57 覆盖
        出口量=0,  # USDA Beef attr_88 覆盖
        国内消费量=0,  # USDA Beef attr_86 覆盖
        供需缺口=0,  # 派生: calculator 计算
    ),
    "2011": YearInput(
        期初存栏=0,
        期初奶用母牛存栏=0,
        期初肉用母牛存栏=0,
        期初育肥公牛存栏=0,
        实际新生犊牛量=0,
        损失量=0,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,
        胴体重=144.5,
        进口量=0,
        出口量=0,
        国内消费量=0,
        供需缺口=0,
    ),
    "2012": YearInput(
        期初存栏=0,
        期初奶用母牛存栏=0,
        期初肉用母牛存栏=0,
        期初育肥公牛存栏=0,
        实际新生犊牛量=0,
        损失量=0,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,
        胴体重=144.5,
        进口量=0,
        出口量=0,
        国内消费量=0,
        供需缺口=0,
    ),
    "2013": YearInput(
        期初存栏=0,
        期初奶用母牛存栏=0,
        期初肉用母牛存栏=0,
        期初育肥公牛存栏=0,
        实际新生犊牛量=0,
        损失量=0,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,
        胴体重=144.5,
        进口量=0,
        出口量=0,
        国内消费量=0,
        供需缺口=0,
    ),
    "2014": YearInput(
        期初存栏=0,
        期初奶用母牛存栏=0,
        期初肉用母牛存栏=0,
        期初育肥公牛存栏=0,
        实际新生犊牛量=0,
        损失量=0,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,
        胴体重=144.5,
        进口量=0,
        出口量=0,
        国内消费量=0,
        供需缺口=0,
    ),
    "2015": YearInput(
        期初存栏=0,
        期初奶用母牛存栏=0,
        期初肉用母牛存栏=0,
        期初育肥公牛存栏=0,
        实际新生犊牛量=0,
        损失量=0,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,
        胴体重=144.5,
        进口量=0,
        出口量=0,
        国内消费量=0,
        供需缺口=0,
    ),
    "2016": YearInput(
        期初存栏=0,
        期初奶用母牛存栏=0,
        期初肉用母牛存栏=0,
        期初育肥公牛存栏=0,
        实际新生犊牛量=0,
        损失量=0,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,
        胴体重=144.5,
        进口量=0,
        出口量=0,
        国内消费量=0,
        供需缺口=0,
    ),
    "2017": YearInput(
        期初存栏=0,
        期初奶用母牛存栏=0,
        期初肉用母牛存栏=0,
        期初育肥公牛存栏=0,
        实际新生犊牛量=0,
        损失量=0,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,
        胴体重=144.5,
        进口量=0,
        出口量=0,
        国内消费量=0,
        供需缺口=0,
    ),
    "2018": YearInput(
        期初存栏=0,
        期初奶用母牛存栏=0,
        期初肉用母牛存栏=0,
        期初育肥公牛存栏=0,
        实际新生犊牛量=0,
        损失量=0,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,
        胴体重=144.5,
        进口量=0,
        出口量=0,
        国内消费量=0,
        供需缺口=0,
    ),
    "2019": YearInput(
        期初存栏=0,
        期初奶用母牛存栏=0,
        期初肉用母牛存栏=0,
        期初育肥公牛存栏=0,
        实际新生犊牛量=0,
        损失量=0,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,
        胴体重=144.5,
        进口量=0,
        出口量=0,
        国内消费量=0,
        供需缺口=0,
    ),
    "2020": YearInput(
        期初存栏=0,
        期初奶用母牛存栏=0,
        期初肉用母牛存栏=0,
        期初育肥公牛存栏=0,
        实际新生犊牛量=0,
        损失量=0,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,
        胴体重=144.5,
        进口量=0,
        出口量=0,
        国内消费量=0,
        供需缺口=0,
    ),
    "2021": YearInput(
        期初存栏=95621,
        期初奶用母牛存栏=13900,
        期初肉用母牛存栏=53400,
        期初育肥公牛存栏=0,  # 派生: attr_20 - attr_23 - attr_25
        实际新生犊牛量=51725,
        损失量=1250,
        净损失=0,  # 派生: calculator 计算
        实际期末奶用母牛存栏=0,  # 派生: 下一年 USDA attr_23
        实际期末肉用母牛存栏=0,  # 派生: 下一年 USDA attr_25
        实际期末育肥公牛存栏=0,  # 派生: 下一年 (attr_20 - attr_23 - attr_25)
        总屠宰量千头=0,  # 派生: USDA Cattle attr_176 (Total Slaughter)
        胴体重=145,
        进口量=3024,
        出口量=17,
        国内消费量=0,  # 派生: USDA Beef attr_86 (Total Domestic Consumption)
        供需缺口=0,  # 派生: calculator 计算
    ),
    "2022": YearInput(
        期初存栏=98172,
        期初奶用母牛存栏=14000,
        期初肉用母牛存栏=56200,
        期初育肥公牛存栏=0,
        实际新生犊牛量=51726,
        损失量=1189,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,  # 派生: USDA Cattle attr_176 (Total Slaughter)
        胴体重=146,
        进口量=3502,
        出口量=20,
        国内消费量=0,
        供需缺口=0,
    ),
    "2023": YearInput(
        期初存栏=102160,
        期初奶用母牛存栏=14050,
        期初肉用母牛存栏=57600,
        期初育肥公牛存栏=0,
        实际新生犊牛量=51727,
        损失量=1114,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,  # 派生: USDA Cattle attr_176 (Total Slaughter)
        胴体重=150,
        进口量=3147,
        出口量=18,
        国内消费量=0,
        供需缺口=0,
    ),
    "2024": YearInput(
        期初存栏=105090,
        期初奶用母牛存栏=14000,
        期初肉用母牛存栏=57500,
        期初育肥公牛存栏=0,
        实际新生犊牛量=51728,
        损失量=1175,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,  # 派生: USDA Cattle attr_176 (Total Slaughter)
        胴体重=137,
        进口量=3743,
        出口量=18,
        国内消费量=0,
        供需缺口=0,
    ),
    "2025": YearInput(
        期初存栏=100470,
        期初奶用母牛存栏=13000,
        期初肉用母牛存栏=49000,
        期初育肥公牛存栏=0,
        实际新生犊牛量=51729,
        损失量=979,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,  # 派生: USDA Cattle attr_176 (Total Slaughter)
        胴体重=143,
        进口量=3188,
        出口量=16,
        国内消费量=0,
        供需缺口=0,
    ),
    "2026": YearInput(
        期初存栏=94037,
        期初奶用母牛存栏=12903,
        期初肉用母牛存栏=50764,
        期初育肥公牛存栏=0,
        实际新生犊牛量=51730,
        损失量=1039,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,  # 派生: USDA Cattle attr_176 (Total Slaughter)
        胴体重=145,
        进口量=3079,
        出口量=16,
        国内消费量=0,
        供需缺口=0,
    ),
    "2027": YearInput(
        期初存栏=95623,
        期初奶用母牛存栏=12870,
        期初肉用母牛存栏=53100,
        期初育肥公牛存栏=0,
        实际新生犊牛量=51731,
        损失量=1039,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,  # 派生: 预测期增长率推导
        胴体重=148,
        进口量=3418,
        出口量=16,
        国内消费量=0,
        供需缺口=0,
    ),
    "2028": YearInput(
        期初存栏=99947,
        期初奶用母牛存栏=12967,
        期初肉用母牛存栏=57038,
        期初育肥公牛存栏=0,
        实际新生犊牛量=51732,
        损失量=1039,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,  # 派生: 预测期增长率推导
        胴体重=150,
        进口量=3776,
        出口量=15,
        国内消费量=0,
        供需缺口=0,
    ),
    "2029": YearInput(
        期初存栏=105820,
        期初奶用母牛存栏=13194,
        期初肉用母牛存栏=60461,
        期初育肥公牛存栏=0,
        实际新生犊牛量=51733,
        损失量=1039,
        净损失=0,
        实际期末奶用母牛存栏=0,
        实际期末肉用母牛存栏=0,
        实际期末育肥公牛存栏=0,
        总屠宰量千头=0,  # 派生: 预测期增长率推导
        胴体重=152,
        进口量=3552,
        出口量=15,
        国内消费量=0,
        供需缺口=0,
    ),
}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 派生辅助函数
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def derive_fattening_beg(
    usda_cattle: dict[str, float] | None,
) -> float | None:
    """期初育肥公牛存栏 = USDA attr_20 - attr_23 - attr_25.

    从 USDA Cattle 年度数据中推导：期初存栏总量减去奶用和肉用母牛，
    剩余即为育肥公牛。

    Args:
        usda_cattle: 单个年份的 USDA Cattle 数据字典，key 为内部字段名

    Returns:
        float 值，如果任一必需字段缺失则返回 None
    """
    if usda_cattle is None:
        return None
    beg_stocks: float | None = usda_cattle.get("beg_stocks")
    dairy_cow_beg: float | None = usda_cattle.get("dairy_cow_beg")
    beef_cow_beg: float | None = usda_cattle.get("beef_cow_beg")
    if beg_stocks is None or dairy_cow_beg is None or beef_cow_beg is None:
        return None
    return beg_stocks - dairy_cow_beg - beef_cow_beg


def derive_ending_dairy(
    year_key: str,
    usda_cattle_all: dict[str, dict[str, float]],
) -> float | None:
    """实际期末奶用母牛存栏 = 下一年 USDA attr_23 (Dairy Cows Beg. Stocks).

    利用 USDA 连续年份数据的交叉验证特性：
    当年实际期末存栏 ≈ 下一年 USDA 公布的期初存栏。

    Args:
        year_key: 当前年份字符串（如 "2021" 或 "2025"）
        usda_cattle_all: load_usda_cattle_overrides() 返回的完整字典

    Returns:
        float 值，如果下一年 USDA 数据不存在则返回 None
    """
    numeric_year: str = year_key.rstrip("E")
    next_year_int: int = int(numeric_year) + 1
    next_year_str: str = str(next_year_int)

    # 延迟导入避免循环依赖
    from backend.src.apps.crawler.cattle_global.infrastructure.services.china_usda_bridge import (
        get_cattle_attr_for_year,
    )

    return get_cattle_attr_for_year(usda_cattle_all, next_year_str, 23)


def derive_ending_beef(
    year_key: str,
    usda_cattle_all: dict[str, dict[str, float]],
) -> float | None:
    """实际期末肉用母牛存栏 = 下一年 USDA attr_25 (Beef Cows Beg. Stocks).

    与 derive_ending_dairy 同理，利用 USDA 连续年份交叉验证。

    Args:
        year_key: 当前年份字符串（如 "2021" 或 "2025"）
        usda_cattle_all: load_usda_cattle_overrides() 返回的完整字典

    Returns:
        float 值，如果下一年 USDA 数据不存在则返回 None
    """
    numeric_year: str = year_key.rstrip("E")
    next_year_int: int = int(numeric_year) + 1
    next_year_str: str = str(next_year_int)

    from backend.src.apps.crawler.cattle_global.infrastructure.services.china_usda_bridge import (
        get_cattle_attr_for_year,
    )

    return get_cattle_attr_for_year(usda_cattle_all, next_year_str, 25)


def derive_ending_fattening(
    year_key: str,
    usda_cattle_all: dict[str, dict[str, float]],
) -> float | None:
    """实际期末育肥公牛存栏 = 下一年 (attr_20 - attr_23 - attr_25).

    利用 USDA 下一年期初存栏数据反推当年期末育肥公牛。

    Args:
        year_key: 当前年份字符串（如 "2021" 或 "2025"）
        usda_cattle_all: load_usda_cattle_overrides() 返回的完整字典

    Returns:
        float 值，如果下一年任一必需字段缺失则返回 None
    """
    numeric_year: str = year_key.rstrip("E")
    next_year_int: int = int(numeric_year) + 1
    next_year_str: str = str(next_year_int)

    from backend.src.apps.crawler.cattle_global.infrastructure.services.china_usda_bridge import (
        get_cattle_attr_for_year,
    )

    next_beg: float | None = get_cattle_attr_for_year(usda_cattle_all, next_year_str, 20)
    next_dairy: float | None = get_cattle_attr_for_year(usda_cattle_all, next_year_str, 23)
    next_beef: float | None = get_cattle_attr_for_year(usda_cattle_all, next_year_str, 25)
    if next_beg is None or next_dairy is None or next_beef is None:
        return None
    return next_beg - next_dairy - next_beef


def apply_forecast_growth(
    inputs: dict[str, YearInput],
    forecast_years: list[str],
) -> dict[str, YearInput]:
    """预测期链式推导：上一年值 × (1 + growth_rate)。

    对指定的预测年份，基于前一年（可能是 USDA 覆盖值或硬编码值）
    逐字段应用 FORECAST_GROWTH_RATES 增长率进行链式推导。

    派生字段（公式计算字段）在预测期中置零，
    由 china_beef_calculator 重新计算。

    Args:
        inputs: 当前混合数据源字典（已应用 USDA 覆盖）
        forecast_years: 预测年份列表（如 ["2027", "2028", "2029"]）

    Returns:
        dict[str, YearInput]: 更新后的混合数据源（原地修改 + 返回引用）
    """
    from backend.src.apps.crawler.cattle_global.infrastructure.services.china_industry_config import (
        FORECAST_GROWTH_RATES,
    )

    # 按年份数字排序确保链式依赖正确
    sorted_forecast = sorted(
        forecast_years,
        key=lambda y: int(y),
    )

    for year in sorted_forecast:
        if year not in inputs:
            continue

        growth_year: str = year  # 纯数字年份，如 "2027"
        inp: YearInput = inputs[year]

        # 找前一年数据（用于链式推导）
        prev_year_int: int = int(growth_year) - 1

        # 尝试多种前一年 key 格式
        prev: YearInput | None = None
        for candidate in [
            str(prev_year_int) + "E",  # 兼容旧的带 E 后缀的 key
            str(prev_year_int),  # 纯数字 key
        ]:
            if candidate in inputs:
                prev = inputs[candidate]
                break

        if prev is None:
            logger.warning(
                "预测期链式推导: %s 的前一年 (%d) 不在 inputs 中，跳过增长率推导",
                year,
                prev_year_int,
            )
            continue

        # 应用增长率
        update_fields: dict[str, float] = {}
        for usda_key, cn_field in GROWTH_FIELD_MAP.items():
            if usda_key not in FORECAST_GROWTH_RATES:
                continue
            rate: float = FORECAST_GROWTH_RATES[usda_key].get(growth_year, 0.0)
            prev_val: float = getattr(prev, cn_field, 0.0)
            update_fields[cn_field] = prev_val * (1.0 + rate)

        # 期初育肥公牛存栏 = 期初存栏 - 期初奶用 - 期初肉用（从已更新的值推导）
        update_fields["期初育肥公牛存栏"] = (
            update_fields.get("期初存栏", getattr(prev, "期初存栏", 0.0))
            - update_fields.get("期初奶用母牛存栏", getattr(prev, "期初奶用母牛存栏", 0.0))
            - update_fields.get("期初肉用母牛存栏", getattr(prev, "期初肉用母牛存栏", 0.0))
        )

        # 其余派生字段置零，由 calculator 重新计算
        update_fields["实际期末奶用母牛存栏"] = 0.0
        update_fields["实际期末肉用母牛存栏"] = 0.0
        update_fields["实际期末育肥公牛存栏"] = 0.0
        update_fields["净损失"] = 0.0
        update_fields["供需缺口"] = 0.0

        inputs[year] = inp.model_copy(update=update_fields)

        logger.info(
            "预测期链式推导: %s ← %s (应用 %d 个字段增长率)",
            year,
            prev_year_int,
            len(update_fields) - 5,  # 减去 5 个置零的派生字段
        )

    return inputs


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 主入口: 混合数据源构建
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def get_inputs_with_usda_overrides() -> dict[str, YearInput]:
    """返回混合数据源的基础输入参数。

    数据流程:
    1. 深拷贝 BASE_INPUTS（7 个派生字段已置零）
    2. USDA Beef/Veal (0111000): 覆盖 imports / exports / domestic_consumption
    3. USDA Cattle (0011000): 覆盖 beg_stocks 等 6 个字段
    4. 公式派生: 期初育肥公牛 / 3 个实际期末 / 国内消费量
    5. 预测期链式推导: 2027-2029 基于增长率推导

    Returns:
        dict[str, YearInput]: 混合数据源，所有派生字段已填充（USDA 覆盖年份）
    """
    # ── 深拷贝 BASE_INPUTS ──
    hybrid: dict[str, YearInput] = {year_key: inp.model_copy() for year_key, inp in BASE_INPUTS.items()}

    # ── Phase 0: USDA Beef/Veal 覆盖 (imports / exports / domestic_consumption) ──
    try:
        from backend.src.apps.crawler.cattle_global.infrastructure.services.china_usda_bridge import (
            load_usda_overrides,
        )

        usda_overrides = load_usda_overrides()
    except Exception as exc:
        logger.warning("无法加载 USDA bridge 模块，回退到全硬编码: %s", exc)
        usda_overrides = {}

    if not usda_overrides:
        logger.info("无 USDA 覆盖数据可用，使用全硬编码 BASE_INPUTS")
    else:
        beef_applied = 0
        for year_key, year_input in hybrid.items():
            numeric_year = year_key.rstrip("E")

            if numeric_year not in usda_overrides:
                continue

            override = usda_overrides[numeric_year]
            update_fields: dict[str, float] = {}

            if "imports" in override:
                update_fields["进口量"] = override["imports"]
            if "exports" in override:
                update_fields["出口量"] = override["exports"]
            if "domestic_consumption" in override:
                update_fields["国内消费量"] = override["domestic_consumption"]

            if update_fields:
                hybrid[year_key] = year_input.model_copy(update=update_fields)
                beef_applied += 1

        logger.info(
            "混合数据源构建完成：USDA Beef/Veal 覆盖 %d/%d 个年份（进口量/出口量/国内消费量）",
            beef_applied,
            len(hybrid),
        )

    # ── Phase 1: USDA Cattle (0011000) 维度覆盖 ──
    try:
        from backend.src.apps.crawler.cattle_global.infrastructure.services.china_usda_bridge import (
            load_usda_cattle_overrides,
        )

        cattle_overrides = load_usda_cattle_overrides()
    except Exception as exc:
        logger.warning(
            "无法加载 USDA Cattle bridge 模块，不影响已有 import/export 覆盖: %s",
            exc,
        )
        cattle_overrides = {}

    if not cattle_overrides:
        logger.info("无 USDA Cattle 覆盖数据可用，Cattle 字段保留硬编码")
    else:
        cattle_applied = 0
        for year_key, year_input in hybrid.items():
            numeric_year = year_key.rstrip("E")

            if numeric_year not in cattle_overrides:
                continue

            override = cattle_overrides[numeric_year]
            update_fields: dict[str, float] = {}

            for usda_key, cn_field in CATTLE_FIELD_MAP.items():
                if usda_key in override:
                    update_fields[cn_field] = override[usda_key]

            if update_fields:
                hybrid[year_key] = year_input.model_copy(update=update_fields)
                cattle_applied += 1

        logger.info(
            "混合数据源构建完成：USDA Cattle 覆盖 %d/%d 个年份的 %d 个字段",
            cattle_applied,
            len(hybrid),
            len(CATTLE_FIELD_MAP),
        )

    # ── Phase 2: 5 字段公式派生 ──
    # 对每个 USDA Cattle 覆盖年份，用公式派生 4 个字段：
    #   - 期初育肥公牛存栏 = attr_20 - attr_23 - attr_25（当前年）
    #   - 实际期末奶用母牛存栏 = 下一年 attr_23
    #   - 实际期末肉用母牛存栏 = 下一年 attr_25
    #   - 实际期末育肥公牛存栏 = 下一年 (attr_20 - attr_23 - attr_25)
    if cattle_overrides:
        derived_count = 0
        for year_key, year_input in hybrid.items():
            numeric_year = year_key.rstrip("E")

            # 当前年 USDA Cattle 数据
            cattle_current: dict[str, float] | None = cattle_overrides.get(numeric_year)
            if cattle_current is None:
                continue

            update_fields: dict[str, float] = {}

            # 期初育肥公牛存栏 = attr_20 - attr_23 - attr_25
            fattening_beg: float | None = derive_fattening_beg(cattle_current)
            if fattening_beg is not None:
                update_fields["期初育肥公牛存栏"] = fattening_beg

            # 实际期末奶用母牛存栏 = 下一年 USDA attr_23
            ending_dairy: float | None = derive_ending_dairy(year_key, cattle_overrides)
            if ending_dairy is not None:
                update_fields["实际期末奶用母牛存栏"] = ending_dairy

            # 实际期末肉用母牛存栏 = 下一年 USDA attr_25
            ending_beef: float | None = derive_ending_beef(year_key, cattle_overrides)
            if ending_beef is not None:
                update_fields["实际期末肉用母牛存栏"] = ending_beef

            # 实际期末育肥公牛存栏 = 下一年 (attr_20 - attr_23 - attr_25)
            ending_fattening: float | None = derive_ending_fattening(year_key, cattle_overrides)
            if ending_fattening is not None:
                update_fields["实际期末育肥公牛存栏"] = ending_fattening

            if update_fields:
                hybrid[year_key] = year_input.model_copy(update=update_fields)
                derived_count += 1

        if derived_count > 0:
            logger.info(
                "公式派生完成：%d 个年份的 4 字段（育肥公牛期初/3 个实际期末）已派生",
                derived_count,
            )

    # ── Phase 2.5: 胴体重覆盖（从可配置参数 CARCASS_WEIGHTS） ──
    # CARCASS_WEIGHTS 对所有年份提供逐年手动值，
    # 覆盖 BASE_INPUTS 硬编码和 USDA 数据中可能存在的胴体重。
    from backend.src.apps.crawler.cattle_global.infrastructure.services.china_industry_config import (
        CARCASS_WEIGHTS,
    )

    carcass_applied = 0
    for year_key, year_input in hybrid.items():
        numeric_year = year_key.rstrip("E")
        if numeric_year in CARCASS_WEIGHTS:
            hybrid[year_key] = year_input.model_copy(update={"胴体重": CARCASS_WEIGHTS[numeric_year]})
            carcass_applied += 1
    if carcass_applied > 0:
        logger.info(
            "胴体重覆盖完成：CARCASS_WEIGHTS 覆盖 %d 个年份",
            carcass_applied,
        )

    # ── Phase 3: 预测期链式推导 (2027-2029) ──
    forecast_years: list[str] = ["2027", "2028", "2029"]
    hybrid = apply_forecast_growth(hybrid, forecast_years)

    # ── Phase 4: 预测期跨年链修复 ──
    # 预测年份的期末字段 = 下一年期初字段（保证跨年恒等式）
    # 覆盖范围：2026→2027, 2027→2028, 2028→2029
    chain_pairs: list[tuple[str, str]] = [
        ("2026", "2027"),
        ("2027", "2028"),
        ("2028", "2029"),
    ]
    backfill_count = 0
    for prev_key, next_key in chain_pairs:
        if prev_key not in hybrid or next_key not in hybrid:
            continue

        prev_inp = hybrid[prev_key]
        next_inp = hybrid[next_key]
        backfill: dict[str, float] = {}

        # 当年期末奶用 = 下一年期初奶用
        if next_inp.期初奶用母牛存栏 > 0:
            backfill["实际期末奶用母牛存栏"] = next_inp.期初奶用母牛存栏

        # 当年期末肉用 = 下一年期初肉用
        if next_inp.期初肉用母牛存栏 > 0:
            backfill["实际期末肉用母牛存栏"] = next_inp.期初肉用母牛存栏

        # 当年期末育肥 = 下一年期初育肥
        if next_inp.期初育肥公牛存栏 > 0:
            backfill["实际期末育肥公牛存栏"] = next_inp.期初育肥公牛存栏

        if backfill:
            hybrid[prev_key] = prev_inp.model_copy(update=backfill)
            backfill_count += 1

    # 最后一个预测年份（2029）没有下一年数据，用期初 × (1 + growth_rate) 估算期末
    last_forecast: str = forecast_years[-1]  # "2029"
    if last_forecast in hybrid:
        last_inp = hybrid[last_forecast]
        from backend.src.apps.crawler.cattle_global.infrastructure.services.china_industry_config import (
            FORECAST_GROWTH_RATES,
        )

        last_backfill: dict[str, float] = {}
        for growth_key, cn_field in [
            ("dairy_cow_beg", "实际期末奶用母牛存栏"),
            ("beef_cow_beg", "实际期末肉用母牛存栏"),
        ]:
            beg_val = getattr(last_inp, cn_field.replace("实际期末", "期初"), 0.0)
            if beg_val > 0 and growth_key in FORECAST_GROWTH_RATES:
                rate = FORECAST_GROWTH_RATES[growth_key].get(last_forecast, 0.0)
                last_backfill[cn_field] = beg_val * (1.0 + rate)
        # 期末育肥公牛 = 期末总存栏 - 期末奶用 - 期末肉用（用期初存栏推导）
        beg_stocks_val = last_inp.期初存栏
        if beg_stocks_val > 0 and "beg_stocks" in FORECAST_GROWTH_RATES:
            rate = FORECAST_GROWTH_RATES["beg_stocks"].get(last_forecast, 0.0)
            ending_total = beg_stocks_val * (1.0 + rate)
            ending_dairy = last_backfill.get("实际期末奶用母牛存栏", 0.0)
            ending_beef = last_backfill.get("实际期末肉用母牛存栏", 0.0)
            last_backfill["实际期末育肥公牛存栏"] = ending_total - ending_dairy - ending_beef
        if last_backfill:
            hybrid[last_forecast] = last_inp.model_copy(update=last_backfill)
            backfill_count += 1
            logger.info("最后预测年 %s 期末字段用增长率估算完成", last_forecast)

    if backfill_count > 0:
        logger.info(
            "跨年链修复完成：%d 个年份的期末字段已从下一年期初回填（含增长率估算）",
            backfill_count,
        )

    # ── Phase 5: 胴体重最终覆盖（预测期链式推导 + 跨年链修复后） ──
    # 预测期链式推导会对 carcass_weight 应用增长率，但 CARCASS_WEIGHTS
    # 已为所有年份（含预测期）提供了手动值，因此需要在此再次覆盖。
    # 这确保所有年份的胴体重始终来自 CARCASS_WEIGHTS 可配置参数。
    carcass_final = 0
    for year_key, year_input in hybrid.items():
        numeric_year = year_key.rstrip("E")
        if numeric_year in CARCASS_WEIGHTS:
            hybrid[year_key] = year_input.model_copy(update={"胴体重": CARCASS_WEIGHTS[numeric_year]})
            carcass_final += 1
    if carcass_final > 0:
        logger.info(
            "胴体重最终覆盖完成：%d 个年份已确认使用 CARCASS_WEIGHTS",
            carcass_final,
        )

    return hybrid
