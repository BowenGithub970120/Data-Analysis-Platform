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
    "veg": {"lags": [1, 3], "category": "food"},  # 28种重点监测蔬菜批发价
    "pork": {"lags": [1, 3], "category": "food"},  # 猪肉批发价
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
    # 食品子项外生变量
    "peanut_oil": {"lags": [1, 3], "category": "food"},
    "egg_wholesale": {"lags": [1, 3], "category": "food"},
    "beef_wholesale": {"lags": [1, 3], "category": "food"},
    "veg28": {"lags": [1, 3], "category": "food"},
    "fruit6": {"lags": [1, 3], "category": "food"},
    "aquatic4": {"lags": [1, 3], "category": "food"},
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
#  食品子项 endog → 外生变量映射
# ═══════════════════════════════════════════════════════════════

SUB_ENDOG_MAP = {
    "food_oil_ring": "peanut_oil",
    "food_meat_ring": "beef_wholesale",
    "food_pork_ring": "pork",
    "food_egg_ring": "egg_wholesale",
    "food_veg_ring": "veg28",
    "food_fruit_ring": "fruit6",
    "food_aquatic_ring": "aquatic4",
    "food_grain_ring": None,      # TODO: 粮食外生变量待确认
    "food_dairy_ring": None,      # TODO: 奶类外生变量待确认
    "food_tobacco_ring": None,    # TODO: 烟酒外生变量待确认
}

# 子项权重列名 → 内生变量列名的映射（与 SUB_ENDOG_MAP 对应，但 key 是 weight_df 中的列名）
SUB_WEIGHT_TO_ENDOG = {
    "oil_weight": "food_oil_ring",
    "meat_weight": "food_meat_ring",
    "pork_weight": "food_pork_ring",
    "egg_weight": "food_egg_ring",
    "vegetable_weight": "food_veg_ring",
    "fruit_weight": "food_fruit_ring",
    "aquatic_weight": "food_aquatic_ring",
    "grain_weight": "food_grain_ring",      # TODO: 待数据源确认
    "dairy_weight": "food_dairy_ring",      # TODO: 待数据源确认
    "tobacco_weight": "food_tobacco_ring",  # TODO: 待数据源确认
}

# 外生变量列名回退：当 SUB_ENDOG_MAP 指定的列不在数据中时，尝试使用回退列名。
# 典型场景：iFinD 将 28 种蔬菜映射为 "veg"，但子项模型期望 "veg28"。
SUB_EXOG_FALLBACK = {
    "veg28": "veg",
}

# ═══════════════════════════════════════════════════════════════
#  子项 SARIMAX order 网格搜索范围
#  p∈[1,2] d∈[0,1] q∈[0,1,2] P∈[0,1] D∈[0,1] Q∈[0,1] s=12
# ═══════════════════════════════════════════════════════════════

SUB_ORDER_GRID = {
    "p_range": (1, 2),
    "d_range": (0, 1),
    "q_range": (0, 2),
    "P_range": (0, 1),
    "D_range": (0, 1),
    "Q_range": (0, 1),
    "s": 12,
}
# ═══════════════════════════════════════════════════════════════
#  分阶段训练 — 变量分组配置
# ═══════════════════════════════════════════════════════════════

# 长窗口外生变量（从 2009-07 起基本齐全，NaN<10%）
STAGED_LONG_EXOG = {
    "food": ["spring_pre", "spring_dur", "spring_post", "pork_l3", "sow_l6", "soi_l1"],
    "nonfood": ["spring_pre", "spring_dur", "spring_post", "crude_l1", "pmi_l1", "ppi_consumer_l1"],
}

# 短窗口外生变量（从 2016-01 起齐全，含食品子项相关）
STAGED_SHORT_EXOG = {
    "food": ["spring_pre", "spring_dur", "spring_post", "veg_l3", "pork_l3", "crb_l1", "coal_l1"],
    "nonfood": ["spring_pre", "spring_dur", "spring_post", "crb_l1", "pmi_l1", "coal_l1"],
}

# 分阶段训练的窗口配置
STAGED_WINDOW_CONFIG = {
    "long_cut_date": "2009-07-01",   # 长窗口起点（non_food_ring 起始）
    "short_cut_date": "2016-01-01",  # 短窗口起点（food_oil/meat 起始）
    "eval_window_months": 36,        # 融合权重评估窗口（最近N个月回溯）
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


# ═══════════════════════════════════════════════════════════════
#  Holt-Winters 指数平滑参数网格与默认值
# ═══════════════════════════════════════════════════════════════

SUB_HW_PARAM_GRID = {
    "trend": ["add", None],
    "damped_trend": [True, False],
    "seasonal": ["add", None],
    "use_boxcox": [False, True],
    "seasonal_periods": [12],
}

SUB_HW_DEFAULT_PARAMS = {
    "trend": "add",
    "seasonal": "add",
    "seasonal_periods": 12,
}


# ═══════════════════════════════════════════════════════════════
#  Hybrid 混合模式配置
# ═══════════════════════════════════════════════════════════════

HYBRID_MODE_CONFIG = {
    "sarimax_first": True,        # SARIMAX 优先
    "fallback_to_hw": True,       # 失败回退 HW
    "convergence_check": "none",  # 收敛判断："none" | "mle_retvals" | "pvalues"
}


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
