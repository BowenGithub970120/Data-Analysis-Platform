"""中国牛肉供需平衡表 API 路由(2026-07 重构,替代旧 global_balance.py)

为中国 cattle-global 'global' tab 提供数据:
- 公式引擎驱动的牛肉供需平衡表(2021-2029)
  (中国 PS&D 字段由公式引擎计算,不直接走 PS&D API)

端点(父 router 前缀 /api/v1/cattle-global):
  GET /china/years                   → 中国平衡表年度列表
  GET /china/table-data              → 中国 4 段公式表(对应 BalanceTable)
  GET /china/kpi                     → 中国最新年度 KPI 卡片

中国部分:
  公式引擎已从 C:\\Users\\Scarcity\\Desktop\\projects\\backend\\services\\ 迁移,
  见 infrastructure.services.china_beef_calculator / china_beef_inputs。
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_calculator import (
    YEARS as CHINA_YEARS,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_calculator import (
    calculate_all as china_calculate_all,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_inputs import (
    get_inputs_with_usda_overrides,
)


class ConfigUpdateRequest(BaseModel):
    """中国平衡表配置更新请求体。

    所有字段可选：只更新传入的字段，未传入的保持不变。
    """

    theoreticalCullRates: dict[str, dict[str, float]] | None = None
    forecastGrowthRates: dict[str, dict[str, float]] | None = None
    carcassWeights: dict[str, float] | None = None


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/china", tags=["Cattle Global 中国供需"])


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
    inputs = get_inputs_with_usda_overrides()
    calc = china_calculate_all(inputs)

    def v(year: str, val: float) -> tuple[str, float]:
        return (year, val)

    def build(entries: list[tuple[str, float]]) -> dict[str, float]:
        return dict(entries)

    # ── 段 1: 理论产能循环 ──
    theoretical_cycle = [
        {
            "label": "期初存栏",
            "category": "理论产能循环",
            "data": build([v(y, inputs[y].期初存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数(USDA)",
        },
        {
            "label": "其中:奶用母牛存栏",
            "category": "理论产能循环",
            "data": build([v(y, inputs[y].期初奶用母牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数(USDA)",
        },
        {
            "label": "其中:肉用母牛存栏",
            "category": "理论产能循环",
            "data": build([v(y, inputs[y].期初肉用母牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数(USDA)",
        },
        {
            "label": "其中:育肥公牛存栏",
            "category": "理论产能循环",
            "data": build([v(y, inputs[y].期初育肥公牛存栏) for y in CHINA_YEARS]),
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
            "data": build([v(y, inputs[y].实际新生犊牛量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数(USDA)",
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
            "data": build([v(y, inputs[y].损失量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数(USDA)",
        },
        {
            "label": "净损失",
            "category": "期末存栏",
            "data": build([v(y, calc[y].净损失) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= (损失量 × 胴体重 / 1000) - (进口量 - 出口量)",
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
            "label": "总屠宰量 YoY%",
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
            "label": "期末存栏 YoY%",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际期末存栏yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "实际期末奶用母牛存栏",
            "category": "期末存栏",
            "data": build([v(y, inputs[y].实际期末奶用母牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "奶用母牛存栏 YoY%",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际期末奶用yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "实际期末肉用母牛存栏",
            "category": "期末存栏",
            "data": build([v(y, inputs[y].实际期末肉用母牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "肉用母牛存栏 YoY%",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际期末肉用yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "实际期末育肥公牛存栏",
            "category": "期末存栏",
            "data": build([v(y, inputs[y].实际期末育肥公牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "育肥公牛存栏 YoY%",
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
            "data": build([v(y, inputs[y].总屠宰量千头) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数(USDA)",
        },
        {
            "label": "胴体重(kg/头)",
            "category": "牛肉供需测算",
            "data": build([v(y, inputs[y].胴体重) for y in CHINA_YEARS]),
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
            "label": "牛肉产量 YoY%",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].牛肉总产量yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "进口量",
            "category": "牛肉供需测算",
            "data": build([v(y, inputs[y].进口量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数(USDA)",
        },
        {
            "label": "进口量 YoY%",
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
            "label": "总供给 YoY%",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].总供给yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "出口量",
            "category": "牛肉供需测算",
            "data": build([v(y, inputs[y].出口量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数(USDA)",
        },
        {
            "label": "国内消费量",
            "category": "牛肉供需测算",
            "data": build([v(y, inputs[y].国内消费量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "国内消费 YoY%",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].国内消费量yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "供需缺口",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].供需缺口) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 牛肉总产量 + 进口量 - 出口量 - 国内消费量",
        },
        {
            "label": "供需缺口 YoY%",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].供需缺口yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
    ]

    return {
        "years": CHINA_YEARS,
        "forecastStartYear": "2025",
        "theoreticalCycle": theoretical_cycle,
        "excessCulling": excess_culling,
        "endingInventory": ending_inventory,
        "supplyDemand": supply_demand,
    }


@router.get("/years")
async def get_china_years() -> dict[str, Any]:
    """返回中国平衡表年度列表(2021-2029, 9 个年度)。"""
    return {"years": CHINA_YEARS}


@router.get("/table-data")
async def get_china_table_data() -> dict[str, Any]:
    """返回中国 4 段公式表(对应前端 BalanceTable 渲染)。

    Returns:
        {
            years: ['2010', ..., '2029'],
            forecastStartYear: '2025',
            theoreticalCycle: [...],
            excessCulling: [...],
            endingInventory: [...],
            supplyDemand: [...]
        }
    """
    return _build_china_table_data()


@router.get("/kpi")
async def get_china_kpi() -> dict[str, Any]:
    """返回中国最新年度 KPI 卡片数据(2029)。"""
    inputs = get_inputs_with_usda_overrides()
    calc = china_calculate_all(inputs)
    latest = CHINA_YEARS[-1]
    c = calc[latest]
    inp = inputs[latest]
    return {
        "latestYear": latest,
        "实际期末存栏": c.实际期末存栏,
        "实际总屠宰量": c.实际总屠宰量,
        "牛肉总产量": c.牛肉总产量,
        "进口量": inp.进口量,
        "总供给": c.总供给,
        "供需缺口": c.供需缺口,
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 配置管理 — 可热更新的参数 API
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/config")
async def get_china_config() -> dict[str, Any]:
    """返回中国平衡表所有可配置参数（理论淘汰比率 + 多余淘汰比例 + 预测增长率）。"""
    from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_config import (
        CARCASS_WEIGHTS,
        FORECAST_GROWTH_RATES,
        THEORETICAL_CULL_RATES,
    )

    return {
        "theoreticalCullRates": THEORETICAL_CULL_RATES,
        "forecastGrowthRates": FORECAST_GROWTH_RATES,
        "carcassWeights": CARCASS_WEIGHTS,
    }


@router.put("/config")
async def update_china_config(body: ConfigUpdateRequest) -> dict[str, Any]:
    """热更新中国平衡表配置参数（内存更新，不持久化到文件）。

    只更新传入的字段；未传入的字段保持不变。
    更新后立即生效 — 下一次 /china/table-data 调用将使用新参数。
    """
    from backend.src.apps.crawler.cattle_global.infrastructure.services import china_beef_config as cfg

    updated: list[str] = []
    if body.theoreticalCullRates is not None:
        cfg.THEORETICAL_CULL_RATES.update(body.theoreticalCullRates)
        updated.append("theoreticalCullRates")
    if body.forecastGrowthRates is not None:
        cfg.FORECAST_GROWTH_RATES.update(body.forecastGrowthRates)
        updated.append("forecastGrowthRates")
    if body.carcassWeights is not None:
        cfg.CARCASS_WEIGHTS.update(body.carcassWeights)
        updated.append("carcassWeights")

    logger.info("china config updated: %s", updated)
    return {"status": "ok", "updated": updated}
