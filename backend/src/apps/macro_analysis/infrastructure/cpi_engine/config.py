"""CPI预测引擎配置 — 模块级常量与辅助函数"""

import re

# ═══════════════════════════════════════════════════════════════
#  春节正月初一日期表（2015-2030）
# ═══════════════════════════════════════════════════════════════

SPRING_TABLE = {
    2015: "2015-02-19",
    2016: "2016-02-08",
    2017: "2017-01-28",
    2018: "2018-02-16",
    2019: "2019-02-05",
    2020: "2020-01-25",
    2021: "2021-02-12",
    2022: "2022-02-01",
    2023: "2023-01-22",
    2024: "2024-02-10",
    2025: "2025-01-29",
    2026: "2026-02-17",
    2027: "2027-02-06",
    2028: "2028-01-26",
    2029: "2029-02-13",
    2030: "2030-02-03",
}

# ═══════════════════════════════════════════════════════════════
#  外生变量元数据（新增变量只需加一行，lag/预测自动处理）
# ═══════════════════════════════════════════════════════════════

EXOG_META = {
    "spring_pre": {"lags": [], "category": "spring"},
    "spring_dur": {"lags": [], "category": "spring"},
    "spring_post": {"lags": [], "category": "spring"},
    "veg": {"lags": [1, 3], "category": "food"},   # 28种重点监测蔬菜批发价
    "pork": {"lags": [1, 3], "category": "food"},   # 猪肉批发价
    "sow": {"lags": [6], "category": "food"},
    "crb": {"lags": [1], "category": "nonfood"},
    "crude": {"lags": [1], "category": "nonfood"},
    "pmi": {"lags": [1], "category": "nonfood"},
    "ppi_consumer": {"lags": [1], "category": "nonfood"},
    "agri_input": {"lags": [1], "category": "food"},
    "m1": {"lags": [6], "category": "nonfood"},
    "soi": {"lags": [1], "category": "food"},
    "coal": {"lags": [1], "category": "nonfood"},
    "pig_grain": {"lags": [3], "category": "food"},
    "bond10y": {"lags": [1], "category": "nonfood"},
}

# ═══════════════════════════════════════════════════════════════
#  SARIMAX 固定参数（研报逐字复制）
# ═══════════════════════════════════════════════════════════════

LONG_PARAMS = {
    "food": {"order": (2, 1, 0), "seasonal_order": (1, 0, 1, 12)},
    "nonfood": {"order": (1, 0, 1), "seasonal_order": (1, 1, 1, 12)},
}

SHORT_PARAMS = {
    "food": {"order": (2, 0, 1), "seasonal_order": (1, 0, 1, 12)},
    "nonfood": {"order": (1, 1, 1), "seasonal_order": (1, 0, 1, 12)},
}

# ═══════════════════════════════════════════════════════════════
#  候选外生变量组合（春节三连续因子）
# ═══════════════════════════════════════════════════════════════

FOOD_CANDIDATE = [
    # 原始东吴6组（spring二元替换为三连续因子）
    ["spring_pre", "spring_dur", "spring_post", "veg_l1", "pork_l1"],
    ["spring_pre", "spring_dur", "spring_post", "veg_l1", "pork_l3"],
    ["spring_pre", "spring_dur", "spring_post", "veg_l1", "sow_l6"],
    ["spring_pre", "spring_dur", "spring_post", "veg_l3", "pork_l1"],
    ["spring_pre", "spring_dur", "spring_post", "veg_l3", "pork_l3"],
    ["spring_pre", "spring_dur", "spring_post", "veg_l3", "sow_l6"],
    # 新增：含农业生产资料价格指数
    ["spring_pre", "spring_dur", "spring_post", "veg_l3", "agri_input_l1"],
    ["spring_pre", "spring_dur", "spring_post", "veg_l3", "pig_grain_l3"],
    # 新增：含SOI天气因子
    ["spring_pre", "spring_dur", "spring_post", "veg_l1", "soi_l1"],
]

NONFOOD_CANDIDATE = [
    # 原始东吴2组（spring替换为三因子）
    ["spring_pre", "spring_dur", "spring_post", "crb_l1", "pmi_l1"],
    ["spring_pre", "spring_dur", "spring_post", "crude_l1", "pmi_l1"],
    # 新增：含PPI生活资料
    ["spring_pre", "spring_dur", "spring_post", "ppi_consumer_l1", "pmi_l1"],
    ["spring_pre", "spring_dur", "spring_post", "ppi_consumer_l1", "crude_l1"],
    # 新增：含M1
    ["spring_pre", "spring_dur", "spring_post", "m1_l6", "pmi_l1"],
    # 新增：含国债收益率
    ["spring_pre", "spring_dur", "spring_post", "bond10y_l1", "pmi_l1"],
    # 新增：含煤炭
    ["spring_pre", "spring_dur", "spring_post", "coal_l1", "pmi_l1"],
]

# ═══════════════════════════════════════════════════════════════
#  最优外生变量组合默认值
# ═══════════════════════════════════════════════════════════════

BEST_LONG_EXOG = {
    "food": ["spring_pre", "spring_dur", "spring_post", "veg_l3", "pork_l3"],
    "nonfood": ["spring_pre", "spring_dur", "spring_post", "crb_l1", "pmi_l1"],
}

BEST_SHORT_EXOG = {
    "food": ["spring_pre", "spring_dur", "spring_post", "veg_l1", "pork_l3"],
    "nonfood": ["spring_pre", "spring_dur", "spring_post", "crude_l1", "pmi_l1"],
}

# ═══════════════════════════════════════════════════════════════
#  辅助函数
# ═══════════════════════════════════════════════════════════════


def get_available_exog_options(category: str = "all") -> list[dict]:
    """从 EXOG_META 生成前端可用的外生变量选项列表。

    Parameters
    ----------
    category : str
        筛选类别：'food'、'nonfood'、'spring' 或 'all'（默认全部）

    Returns
    -------
    list[dict]
        每个元素包含 name、category、lags 字段
    """
    options = []
    for name, meta in EXOG_META.items():
        if category != "all" and meta["category"] != category:
            continue
        options.append(
            {
                "name": name,
                "category": meta["category"],
                "lags": meta["lags"],
            }
        )
    return options


def get_base_name(col_name: str) -> str:
    """去除 _l数字 后缀，得到基础变量名。例如 'veg_l3' -> 'veg'。

    Parameters
    ----------
    col_name : str
        列名（可能含滞后后缀）

    Returns
    -------
    str
        基础变量名
    """
    return re.sub(r"_l\d+$", "", col_name)
