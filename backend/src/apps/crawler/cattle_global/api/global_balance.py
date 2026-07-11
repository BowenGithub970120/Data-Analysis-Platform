"""全球供需平衡表 API 路由(2026-07-11 新增)

为 cattle-global 'global' tab 提供数据:
- USDA PS&D (Production, Supply & Distribution) 多年×多国×多指标
- 中国专属: 公式引擎驱动的牛肉供需平衡表(2021-2029E)

端点(父 router 前缀 /api/v1/cattle-global):
  GET /global/balance                       → 7 国供需平衡表(USDA PS&D 占位)
  GET /global/balance/countries             → 7 国列表
  GET /global/balance/metrics               → 指标定义
  GET /global/china/years                   → 中国平衡表年度列表
  GET /global/china/table-data              → 中国 4 段公式表(对应 BalanceTable)
  GET /global/china/kpi                     → 中国最新年度 KPI 卡片

USDA PS&D 部分:
  当前为骨架版本,数据来自前端占位结构。后续会接入 USDA PSD Online API,
  通过新增 usda_psd_adapter + usda_psd_collector 完成实际拉取。

中国部分:
  公式引擎已从 C:\\Users\\Scarcity\\Desktop\\projects\\backend\\services\\ 迁移,
  见 infrastructure.services.china_beef_calculator / china_beef_inputs。
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter

from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_calculator import (
    YEARS as CHINA_YEARS,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_calculator import (
    calculate_all as china_calculate_all,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_inputs import (
    BASE_INPUTS as CHINA_BASE_INPUTS,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/global", tags=["Cattle Global 全球供需"])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# USDA PS&D — 全球供需平衡表(骨架版,等待 adapter 实现)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# 7 国平衡表覆盖范围(与 cattle-global 9 tab 国家范围一致,去掉 brazil/argentina 单国 tab)
GLOBAL_COUNTRIES: list[dict[str, str]] = [
    {"code": "US", "name": "美国", "tabName": "usa"},
    {"code": "BR", "name": "巴西", "tabName": "brazil"},
    {"code": "AR", "name": "阿根廷", "tabName": "argentina"},
    {"code": "UY", "name": "乌拉圭", "tabName": "uruguay"},
    {"code": "AU", "name": "澳大利亚", "tabName": "australia"},
    {"code": "NZ", "name": "新西兰", "tabName": "new_zealand"},
    {"code": "CN", "name": "中国", "tabName": "china"},
]

# 平衡表核心指标(USDA PS&D 标准字段)
GLOBAL_METRICS: list[dict[str, str]] = [
    {"code": "production", "name": "产量", "unit": "千吨", "color": "#5B8DEF"},
    {"code": "imports", "name": "进口量", "unit": "千吨", "color": "#22C55E"},
    {"code": "exports", "name": "出口量", "unit": "千吨", "color": "#F59E0B"},
    {"code": "domesticConsumption", "name": "国内消费", "unit": "千吨", "color": "#EF4444"},
    {"code": "endingStocks", "name": "期末库存", "unit": "千吨", "color": "#8B5CF6"},
]

# USDA PS&D 年份范围(2010 历史 + 5 年预测 = 当前 2026 → 2030E)
GLOBAL_YEARS: list[str] = [
    "2010",
    "2011",
    "2012",
    "2013",
    "2014",
    "2015",
    "2016",
    "2017",
    "2018",
    "2019",
    "2020",
    "2021",
    "2022",
    "2023",
    "2024",
    "2025",
    "2026E",
    "2027E",
    "2028E",
    "2029E",
    "2030E",
]


@router.get("/balance")
async def get_global_balance() -> dict[str, Any]:
    """获取 7 国供需平衡表(USDA PS&D,骨架版)。

    骨架版返回空数据结构和元信息,前端 section 会渲染'暂无数据'空态。
    后续接入 USDA PSD Online API 后,这里返回实际数据矩阵。

    Returns:
        {
            years: ['2010', ..., '2030E'],
            countries: [{code, name, tabName}, ...],
            metrics: [{code, name, unit, color}, ...],
            data: {countryCode: {metricCode: {year: value, ...}, ...}, ...},
            source: 'USDA PS&D (Production, Supply & Distribution)',
            note: '骨架版本,数据待接入'
        }
    """
    return {
        "years": GLOBAL_YEARS,
        "countries": GLOBAL_COUNTRIES,
        "metrics": GLOBAL_METRICS,
        "data": {c["code"]: {m["code"]: {} for m in GLOBAL_METRICS} for c in GLOBAL_COUNTRIES},
        "source": "USDA PS&D (Production, Supply & Distribution)",
        "note": "骨架版本,USDA PSD Online API 待接入。已迁移中国数据,见 /global/china/*",
    }


@router.get("/balance/countries")
async def get_global_countries() -> dict[str, Any]:
    """返回 7 国列表(含 tab 映射,用于在 cattle-global menu 中跳转)。"""
    return {"countries": GLOBAL_COUNTRIES}


@router.get("/balance/metrics")
async def get_global_metrics() -> dict[str, Any]:
    """返回平衡表指标定义(用于前端 KPI 卡片和图例)。"""
    return {"metrics": GLOBAL_METRICS}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 中国专属 — 公式引擎驱动的 4 段平衡表
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _build_china_table_data() -> dict[str, Any]:
    """构建中国 4 段公式表数据(对应前端 BalanceTable 渲染)。

    4 段:
      - theoreticalCycle: 理论产能循环(期初存栏→理论新生犊牛→理论屠宰→理论期末存栏)
      - excessCulling:    多余淘汰测算(理论新生量与实际差额→多余淘汰比例)
      - endingInventory:  期末存栏(实际屠宰量、实际期末存栏、yoy 变化)
      - supplyDemand:     牛肉供需测算(产量、进口、总供给、消费、供需缺口)
    """
    calc = china_calculate_all(CHINA_BASE_INPUTS)

    def v(year: str, val: float) -> tuple[str, float]:
        return (year, val)

    def build(entries: list[tuple[str, float]]) -> dict[str, float]:
        return dict(entries)

    # ── 段 1: 理论产能循环 ──
    theoretical_cycle = [
        {
            "label": "期初存栏",
            "category": "理论产能循环",
            "data": build([v(y, CHINA_BASE_INPUTS[y].期初存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "其中:奶用母牛存栏",
            "category": "理论产能循环",
            "data": build([v(y, CHINA_BASE_INPUTS[y].期初奶用母牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "其中:肉用母牛存栏",
            "category": "理论产能循环",
            "data": build([v(y, CHINA_BASE_INPUTS[y].期初肉用母牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "其中:育肥公牛存栏",
            "category": "理论产能循环",
            "data": build([v(y, CHINA_BASE_INPUTS[y].期初育肥公牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "理论新生犊牛(奶用母牛)",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论新生犊牛奶用) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 奶用母牛存栏 × 55%",
        },
        {
            "label": "直接淘汰量(E*10%)",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].直接淘汰量奶用) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论新生犊牛(奶) × 10%",
        },
        {
            "label": "小母牛(补充奶用母牛存栏)",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].小母牛补充奶用) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= (理论新生犊牛(奶) - 直接淘汰量(奶)) × 50%",
        },
        {
            "label": "小公牛(转为育肥公牛存栏)",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].小公牛转育肥奶用) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= (理论新生犊牛(奶) - 直接淘汰量(奶)) × 50%",
        },
        {
            "label": "理论新生犊牛(肉用母牛)",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论新生犊牛肉用) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 肉用母牛存栏 × 100%",
        },
        {
            "label": "直接淘汰量",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].直接淘汰量肉用) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论新生犊牛(肉) × 10%",
        },
        {
            "label": "小母牛(补肉用母牛)",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].小母牛补肉用) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= (理论新生犊牛(肉) - 直接淘汰量(肉)) × 50%",
        },
        {
            "label": "小公牛(补育肥公牛)",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].小公牛补育肥肉用) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= (理论新生犊牛(肉) - 直接淘汰量(肉)) × 50%",
        },
        {
            "label": "理论新生犊牛总量",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论新生犊牛总量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 小母牛(奶) + 小公牛(奶) + 小母牛(肉) + 小公牛(肉)",
        },
        {
            "label": "理论奶用母牛淘汰",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论奶用母牛淘汰) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 奶用母牛存栏 × 20%",
        },
        {
            "label": "理论肉用母牛淘汰",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论肉用母牛淘汰) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 肉用母牛存栏 × 25%",
        },
        {
            "label": "理论育肥公牛出栏",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论育肥公牛出栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 育肥公牛存栏 × 65%",
        },
        {
            "label": "理论总屠宰量",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论总屠宰量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论奶用淘汰 + 理论肉用淘汰 + 理论育肥出栏",
        },
        {
            "label": "理论期末奶用母牛存栏",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论期末奶用母牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 期初奶用 + 小母牛(奶) - 理论奶用淘汰",
        },
        {
            "label": "理论期末肉用母牛存栏",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论期末肉用母牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 期初肉用 + 小母牛(肉) - 理论肉用淘汰",
        },
        {
            "label": "理论期末育肥公牛存栏",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论期末育肥公牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 期初育肥 + 小公牛(奶) + 小公牛(肉) - 理论育肥出栏",
        },
        {
            "label": "理论期末总存栏",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论期末总存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论期末奶用 + 理论期末肉用 + 理论期末育肥",
        },
    ]

    # ── 段 2: 多余淘汰测算 ──
    excess_culling = [
        {
            "label": "实际新生犊牛量",
            "category": "多余淘汰测算",
            "data": build([v(y, CHINA_BASE_INPUTS[y].实际新生犊牛量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "多余犊牛淘汰(理论新生量与实际差额)",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余犊牛淘汰) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论新生犊牛总量 - 实际新生犊牛量",
        },
        {
            "label": "多余淘汰比例(犊牛)",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余淘汰比例犊牛) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= 多余犊牛淘汰 / (期初奶用 + 期初肉用)",
        },
        {
            "label": "多余奶用母牛屠宰量",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余奶用母牛屠宰量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论期末奶用(本年) - 期初奶用(下一年)",
        },
        {
            "label": "多余淘汰比例(奶用母牛)",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余淘汰比例奶用母牛) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= 多余奶用母牛屠宰量 / 期初奶用存栏",
        },
        {
            "label": "多余肉用母牛屠宰量",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余肉用母牛屠宰量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论期末肉用(本年) - 期初肉用(下一年)",
        },
        {
            "label": "多余淘汰比例(肉用母牛)",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余淘汰比例肉用母牛) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= 多余肉用母牛屠宰量 / 期初肉用存栏",
        },
        {
            "label": "多余育肥公牛屠宰量",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余育肥公牛屠宰量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论期末育肥(本年) - 多余犊牛淘汰 - 期初育肥(下一年)",
        },
        {
            "label": "多余淘汰比例(育肥公牛)",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余淘汰比例育肥公牛) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= 多余育肥公牛屠宰量 / 期初育肥存栏",
        },
        {
            "label": "多余淘汰总量",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余淘汰总量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 多余奶用 + 多余肉用 + 多余育肥",
        },
    ]

    # ── 段 3: 期末存栏 ──
    ending_inventory = [
        {
            "label": "损失量(千头,USDA)",
            "category": "期末存栏",
            "data": build([v(y, CHINA_BASE_INPUTS[y].损失量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数(USDA)",
        },
        {
            "label": "净损失(损失量-净进口量)",
            "category": "期末存栏",
            "data": build([v(y, CHINA_BASE_INPUTS[y].净损失) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "实际总屠宰量",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际总屠宰量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论总屠宰量 + 多余淘汰总量 - 净损失",
        },
        {
            "label": "yoy",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际总屠宰量yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "实际期末存栏",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际期末存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论期末总存栏 - 多余淘汰总量 - 多余犊牛淘汰",
        },
        {
            "label": "yoy",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际期末存栏yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "实际期末奶用母牛存栏",
            "category": "期末存栏",
            "data": build([v(y, CHINA_BASE_INPUTS[y].实际期末奶用母牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "yoy",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际期末奶用yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "实际期末肉用母牛存栏",
            "category": "期末存栏",
            "data": build([v(y, CHINA_BASE_INPUTS[y].实际期末肉用母牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "yoy",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际期末肉用yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "实际期末育肥公牛存栏",
            "category": "期末存栏",
            "data": build([v(y, CHINA_BASE_INPUTS[y].实际期末育肥公牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "yoy",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际期末育肥yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
    ]

    # ── 段 4: 牛肉供需测算 ──
    supply_demand = [
        {
            "label": "总屠宰量(千头)",
            "category": "牛肉供需测算",
            "data": build([v(y, CHINA_BASE_INPUTS[y].总屠宰量千头) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "胴体重(kg/头)",
            "category": "牛肉供需测算",
            "data": build([v(y, CHINA_BASE_INPUTS[y].胴体重) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数(kg/头)",
        },
        {
            "label": "牛肉总产量",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].牛肉总产量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 总屠宰量 × 胴体重 / 1000",
        },
        {
            "label": "yoy",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].牛肉总产量yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "进口量",
            "category": "牛肉供需测算",
            "data": build([v(y, CHINA_BASE_INPUTS[y].进口量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "yoy",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].进口量yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "总供给",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].总供给) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 牛肉总产量 + 进口量",
        },
        {
            "label": "yoy",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].总供给yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "出口量",
            "category": "牛肉供需测算",
            "data": build([v(y, CHINA_BASE_INPUTS[y].出口量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "国内消费量",
            "category": "牛肉供需测算",
            "data": build([v(y, CHINA_BASE_INPUTS[y].国内消费量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "yoy",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].国内消费量yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "供需缺口",
            "category": "牛肉供需测算",
            "data": build([v(y, CHINA_BASE_INPUTS[y].供需缺口) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数(分析师估算)",
        },
    ]

    return {
        "years": CHINA_YEARS,
        "theoreticalCycle": theoretical_cycle,
        "excessCulling": excess_culling,
        "endingInventory": ending_inventory,
        "supplyDemand": supply_demand,
    }


@router.get("/china/years")
async def get_china_years() -> dict[str, Any]:
    """返回中国平衡表年度列表(2021-2029E, 9 个年度)。"""
    return {"years": CHINA_YEARS}


@router.get("/china/table-data")
async def get_china_table_data() -> dict[str, Any]:
    """返回中国 4 段公式表(对应前端 BalanceTable 渲染)。

    Returns:
        {
            years: ['2021', ..., '2029E'],
            theoreticalCycle: [...],
            excessCulling: [...],
            endingInventory: [...],
            supplyDemand: [...]
        }
    """
    return _build_china_table_data()


@router.get("/china/kpi")
async def get_china_kpi() -> dict[str, Any]:
    """返回中国最新年度 KPI 卡片数据(2029E)。"""
    calc = china_calculate_all(CHINA_BASE_INPUTS)
    latest = CHINA_YEARS[-1]
    c = calc[latest]
    inp = CHINA_BASE_INPUTS[latest]
    return {
        "latestYear": latest,
        "实际期末存栏": c.实际期末存栏,
        "实际总屠宰量": c.实际总屠宰量,
        "牛肉总产量": c.牛肉总产量,
        "进口量": inp.进口量,
        "总供给": c.总供给,
        "供需缺口": inp.供需缺口,
    }
