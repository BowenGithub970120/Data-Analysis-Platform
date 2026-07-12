"""国内散养肉牛成本收益 —— 指标配置。

定义同花顺 iFinD 导出的 49 个指标元数据（3 个分类），
供 cost_benefit_parser 使用。

Excel 实际列结构 (50列: 1年份 + 49指标):
  col 0 = 年份
  col 1-19  = 成本收益汇总 (19个指标, 含主产品产量+平均饲养天数)
  col 20-42 = 每头物质与服务费用明细 (23个指标)
  col 43-49 = 每头人工成本明细 (7个指标)
"""

from __future__ import annotations

# ━━━ 指标定义 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 每个指标 = (中文名, 单位, col_index)
# col_index = 0-based，对应 Excel 数据列索引 (不含年份列)

# 成本收益汇总 (col 0-18, 19 个指标)
COST_SUMMARY: list[tuple[str, str, int]] = [
    ("主产品产量", "公斤/头", 0),
    ("产值合计", "元/头", 1),
    ("主产品产值", "元/头", 2),
    ("副产品产值", "元/头", 3),
    ("总成本", "元/头", 4),
    ("生产成本", "元/头", 5),
    ("物质与服务费用", "元/头", 6),
    ("人工成本", "元/头", 7),
    ("家庭用工折价", "元/头", 8),
    ("雇工费用", "元/头", 9),
    ("土地成本", "元/头", 10),
    ("净利润", "元/头", 11),
    ("成本利润率", "%", 12),
    ("平均出售价格", "元/50公斤", 13),
    ("总成本(50公斤)", "元/50公斤", 14),
    ("生产成本(50公斤)", "元/50公斤", 15),
    ("净利润(50公斤)", "元/50公斤", 16),
    ("每核算单位用工数量", "日", 17),
    ("平均饲养天数", "天", 18),
]

# 每头物质与服务费用明细 (col 19-41, 23 个指标)
MATERIAL_COST: list[tuple[str, str, int]] = [
    ("仔畜重量", "公斤/头", 19),
    ("精饲料数量", "公斤/头", 20),
    ("耗粮数量", "公斤/头", 21),
    ("物质与服务费用合计", "元/头", 22),
    ("直接费用", "元/头", 23),
    ("仔畜费", "元/头", 24),
    ("精饲料费", "元/头", 25),
    ("青粗饲料费", "元/头", 26),
    ("饲料加工费", "元/头", 27),
    ("水费", "元/头", 28),
    ("燃料动力费", "元/头", 29),
    ("电费", "元/头", 30),
    ("煤费", "元/头", 31),
    ("其他燃料动力费", "元/头", 32),
    ("医疗防疫费", "元/头", 33),
    ("死亡损失费", "元/头", 34),
    ("工具材料费", "元/头", 35),
    ("修理维护费", "元/头", 36),
    ("间接费用", "元/头", 37),
    ("固定资产折旧", "元/头", 38),
    ("保险费", "元/头", 39),
    ("管理费", "元/头", 40),
    ("销售费", "元/头", 41),
]

# 每头人工成本明细 (col 42-48, 7 个指标)
LABOR_COST: list[tuple[str, str, int]] = [
    ("人工成本合计", "元/头", 42),
    ("家庭用工折价", "元/头", 43),
    ("家庭用工天数", "日", 44),
    ("劳动日工价", "元/日", 45),
    ("雇工费用", "元/头", 46),
    ("雇工天数", "日", 47),
    ("雇工工价", "元/日", 48),
]

# ━━━ 分类映射 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CATEGORY_MAP: dict[str, list[tuple[str, str, int]]] = {
    "costSummary": COST_SUMMARY,
    "materialCost": MATERIAL_COST,
    "laborCost": LABOR_COST,
}

CATEGORY_NAMES: dict[str, str] = {
    "costSummary": "成本收益汇总",
    "materialCost": "每头物质与服务费用明细",
    "laborCost": "每头人工成本明细",
}

# 所有指标的展平列表
_ALL_INDICATORS: list[tuple[str, str, int, str]] = []
for _cat_key, _indicators in CATEGORY_MAP.items():
    for _name, _unit, _col in _indicators:
        _ALL_INDICATORS.append((_name, _unit, _col, _cat_key))

# col_index → (name, unit, category_key)
_COL_INDEX_MAP: dict[int, tuple[str, str, str]] = {col: (name, unit, cat) for name, unit, col, cat in _ALL_INDICATORS}


# ━━━ 公共 API ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def get_all_indicators() -> dict[str, list[tuple[str, str, int]]]:
    return dict(CATEGORY_MAP)


def get_indicators_by_category(category: str) -> list[tuple[str, str, int]]:
    return CATEGORY_MAP.get(category, [])


def get_indicator_by_col(col_index: int) -> tuple[str, str, str] | None:
    return _COL_INDEX_MAP.get(col_index)


def get_col_index_map() -> dict[int, tuple[str, str, str]]:
    return dict(_COL_INDEX_MAP)


def get_total_indicator_count() -> int:
    return len(_ALL_INDICATORS)
