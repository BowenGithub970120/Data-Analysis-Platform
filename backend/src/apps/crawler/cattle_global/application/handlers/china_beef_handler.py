"""China Beef balance-sheet Handler.

Wraps the china_beef calculator and inputs (infrastructure services) behind a
clean application-layer interface, so the API route does not import infrastructure directly.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_calculator import (
    YEARS as CHINA_YEARS,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_calculator import (
    calculate_all as china_calculate_all,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_inputs import (
    get_inputs_with_usda_overrides,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ChinaBeefTableQuery:
    """Query for the China beef balance-sheet 4-segment table."""


@dataclass(frozen=True)
class ChinaBeefKpiQuery:
    """Query for the China beef latest-year KPI cards."""


@dataclass(frozen=True)
class ChinaBeefConfigQuery:
    """Query for reading/updating China beef config parameters."""


@dataclass(frozen=True)
class ChinaBeefConfigUpdate:
    """Command for updating China beef config parameters (hot-reload, in-memory)."""

    theoretical_cull_rates: dict[str, dict[str, float]] | None = None
    forecast_growth_rates: dict[str, dict[str, float]] | None = None
    carcass_weights: dict[str, float] | None = None


class ChinaBeefHandler:
    """Handler for China beef balance-sheet queries and config management.

    Delegates to infrastructure-layer calculator and input services.
    """

    # ── table-data helpers ────────────────────────────────────────────────

    def _build_china_table_data(self) -> dict[str, Any]:
        """Build the China 4-segment formula table (corresponds to frontend BalanceTable).

        4 segments:
          - theoreticalCycle:  theoretical capacity cycle
          - excessCulling:     excess culling estimation
          - endingInventory:   ending inventory
          - supplyDemand:      beef supply-demand estimation
        """
        inputs = get_inputs_with_usda_overrides()
        calc = china_calculate_all(inputs)

        def v(year: str, val: float) -> tuple[str, float]:
            return (year, val)

        def build(entries: list[tuple[str, float]]) -> dict[str, float]:
            return dict(entries)

        # ── Segment 1: theoretical capacity cycle ──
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

        # ── Segment 2: excess culling ──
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

        # ── Segment 3: ending inventory ──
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

        # ── Segment 4: beef supply-demand ──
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

    # ── public handler methods ────────────────────────────────────────────

    def handle_years(self) -> dict[str, Any]:
        """Return China balance-sheet year list (2021-2029, 9 years)."""
        return {"success": True, "data": {"years": CHINA_YEARS}}

    def handle_table_data(self) -> dict[str, Any]:
        """Return China 4-segment formula table (for frontend BalanceTable)."""
        return {"success": True, "data": self._build_china_table_data()}

    def handle_kpi(self) -> dict[str, Any]:
        """Return China latest-year KPI card data (2029)."""
        inputs = get_inputs_with_usda_overrides()
        calc = china_calculate_all(inputs)
        latest = CHINA_YEARS[-1]
        c = calc[latest]
        inp = inputs[latest]
        return {
            "success": True,
            "data": {
                "latestYear": latest,
                "实际期末存栏": c.实际期末存栏,
                "实际总屠宰量": c.实际总屠宰量,
                "牛肉总产量": c.牛肉总产量,
                "进口量": inp.进口量,
                "总供给": c.总供给,
                "供需缺口": c.供需缺口,
            },
        }

    def handle_get_config(self) -> dict[str, Any]:
        """Return all configurable parameters (hot-reloadable)."""
        from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_config import (
            CARCASS_WEIGHTS,
            FORECAST_GROWTH_RATES,
            THEORETICAL_CULL_RATES,
        )

        return {
            "success": True,
            "data": {
                "theoreticalCullRates": THEORETICAL_CULL_RATES,
                "forecastGrowthRates": FORECAST_GROWTH_RATES,
                "carcassWeights": CARCASS_WEIGHTS,
            },
        }

    def handle_update_config(self, update: ChinaBeefConfigUpdate) -> dict[str, Any]:
        """Hot-reload China balance-sheet config (in-memory, not persisted).

        Only updates fields that are provided; others remain unchanged.
        Takes effect immediately — the next /china/table-data call uses new params.
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.services import china_beef_config as cfg

        updated: list[str] = []
        if update.theoretical_cull_rates is not None:
            cfg.THEORETICAL_CULL_RATES.update(update.theoretical_cull_rates)
            updated.append("theoreticalCullRates")
        if update.forecast_growth_rates is not None:
            cfg.FORECAST_GROWTH_RATES.update(update.forecast_growth_rates)
            updated.append("forecastGrowthRates")
        if update.carcass_weights is not None:
            cfg.CARCASS_WEIGHTS.update(update.carcass_weights)
            updated.append("carcassWeights")

        logger.info("china config updated: %s", updated)
        return {"success": True, "data": {"status": "ok", "updated": updated}}
