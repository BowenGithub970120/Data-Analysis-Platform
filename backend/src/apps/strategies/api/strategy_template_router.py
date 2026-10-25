"""策略模板库路由 — 模板CRUD + 克隆

提供预置量化策略模板的查询、详情和克隆功能。
T04 P1-3
"""

import uuid

from fastapi import APIRouter
from pydantic import BaseModel

from backend.src.apps import ROUTER_PREFIX

router = APIRouter(prefix=f"{ROUTER_PREFIX}/strategy-templates", tags=["strategy-templates"])


class CloneRequest(BaseModel):
    """模板克隆请求体"""

    template_id: str
    new_strategy_name: str


# ── 预置模板数据 ──────────────────────────────────────────────
# 作为常量提供，后续可迁移至数据库

BUILTIN_TEMPLATES: list[dict] = [
    {
        "id": "tpl-sma-cross",
        "name": "双均线交叉策略",
        "category": "trend",
        "description": "经典的双均线交叉策略，当短期均线上穿长期均线时买入，下穿时卖出。适合趋势明显的市场。",
        "tags": ["均线", "趋势跟踪", "入门"],
        "difficulty": "beginner",
        "code": (
            "# 双均线交叉策略\n"
            "class SMACrossStrategy(bt.Strategy):\n"
            "    params = (('fast', 5), ('slow', 20))\n"
            "    def __init__(self):\n"
            "        self.fast_ma = bt.indicators.SMA(self.data.close, period=self.params.fast)\n"
            "        self.slow_ma = bt.indicators.SMA(self.data.close, period=self.params.slow)\n"
            "        self.crossover = bt.indicators.CrossOver(self.fast_ma, self.slow_ma)\n"
            "    def next(self):\n"
            "        if self.crossover > 0:\n"
            "            self.buy()\n"
            "        elif self.crossover < 0:\n"
            "            self.sell()"
        ),
        "default_params": {"fast": 5, "slow": 20},
        "usage_count": 1280,
        "created_at": "2025-01-15T00:00:00",
    },
    {
        "id": "tpl-turtle",
        "name": "海龟交易策略",
        "category": "trend",
        "description": "基于Richard Dennis的海龟交易法则，使用唐奇安通道突破入场，ATR止损。",
        "tags": ["海龟", "突破", "趋势"],
        "difficulty": "intermediate",
        "code": (
            "# 海龟交易策略\n"
            "class TurtleStrategy(bt.Strategy):\n"
            "    params = (('entry_period', 20), ('exit_period', 10), ('atr_period', 20))\n"
            "    def __init__(self):\n"
            "        self.entry_high = bt.indicators.Highest(self.data.high, period=self.params.entry_period)\n"
            "        self.entry_low = bt.indicators.Lowest(self.data.low, period=self.params.entry_period)\n"
            "        self.exit_high = bt.indicators.Highest(self.data.high, period=self.params.exit_period)\n"
            "        self.exit_low = bt.indicators.Lowest(self.data.low, period=self.params.exit_period)\n"
            "        self.atr = bt.indicators.ATR(self.data, period=self.params.atr_period)\n"
            "    def next(self):\n"
            "        if self.data.close[0] > self.entry_high[-1]:\n"
            "            self.buy()\n"
            "        elif self.data.close[0] < self.exit_low[-1]:\n"
            "            self.close()"
        ),
        "default_params": {"entry_period": 20, "exit_period": 10, "atr_period": 20},
        "usage_count": 890,
        "created_at": "2025-02-20T00:00:00",
    },
    {
        "id": "tpl-bollinger",
        "name": "布林带均值回归",
        "category": "mean-reversion",
        "description": "基于布林带的均值回归策略，价格触及下轨时买入，回归中轨时卖出。",
        "tags": ["布林带", "均值回归", "震荡"],
        "difficulty": "beginner",
        "code": (
            "# 布林带均值回归策略\n"
            "class BollingerStrategy(bt.Strategy):\n"
            "    params = (('period', 20), ('devfactor', 2))\n"
            "    def __init__(self):\n"
            "        self.bollinger = bt.indicators.BollingerBands(self.data.close, period=self.params.period, devfactor=self.params.devfactor)\n"
            "    def next(self):\n"
            "        if self.data.close[0] <= self.bollinger.lines.bot[0]:\n"
            "            self.buy()\n"
            "        elif self.data.close[0] >= self.bollinger.lines.mid[0]:\n"
            "            self.close()"
        ),
        "default_params": {"period": 20, "devfactor": 2},
        "usage_count": 650,
        "created_at": "2025-03-10T00:00:00",
    },
    {
        "id": "tpl-momentum",
        "name": "动量轮动策略",
        "category": "trend",
        "description": "基于动量的轮动策略，选择近期表现最强的标的，定期调仓。",
        "tags": ["动量", "轮动", "选股"],
        "difficulty": "intermediate",
        "code": (
            "# 动量轮动策略\n"
            "class MomentumRotation(bt.Strategy):\n"
            "    params = (('lookback', 60), ('top_n', 3), ('rebalance_days', 20))\n"
            "    def __init__(self):\n"
            "        self.returns = {}\n"
            "        for d in self.datas:\n"
            "            self.returns[d] = bt.indicators.ROC(d.close, period=self.params.lookback)\n"
            "    def next(self):\n"
            "        if len(self) % self.params.rebalance_days == 0:\n"
            "            ranked = sorted(self.datas, key=lambda d: self.returns[d][0], reverse=True)\n"
            "            for d in ranked[:self.params.top_n]:\n"
            "                self.order_target_percent(d, target=1.0/self.params.top_n)"
        ),
        "default_params": {"lookback": 60, "top_n": 3, "rebalance_days": 20},
        "usage_count": 450,
        "created_at": "2025-04-05T00:00:00",
    },
    {
        "id": "tpl-grid",
        "name": "网格交易策略",
        "category": "arbitrage",
        "description": "经典的网格交易策略，在价格区间内设置多个买卖档位，自动低买高卖。",
        "tags": ["网格", "震荡", "套利"],
        "difficulty": "beginner",
        "code": (
            "# 网格交易策略\n"
            "class GridStrategy(bt.Strategy):\n"
            "    params = (('grid_spacing', 0.02), ('grid_levels', 5), ('base_price', None))\n"
            "    def __init__(self):\n"
            "        self.grids = []\n"
            "        base = self.params.base_price or self.data.close[0]\n"
            "        for i in range(1, self.params.grid_levels + 1):\n"
            "            self.grids.append({'buy': base * (1 - i * self.params.grid_spacing), 'sell': base * (1 + i * self.params.grid_spacing)})\n"
            "    def next(self):\n"
            "        for grid in self.grids:\n"
            "            if self.data.close[0] <= grid['buy']:\n"
            "                self.buy()\n"
            "            elif self.data.close[0] >= grid['sell']:\n"
            "                self.sell()"
        ),
        "default_params": {"grid_spacing": 0.02, "grid_levels": 5},
        "usage_count": 320,
        "created_at": "2025-05-18T00:00:00",
    },
]


# ── API 端点 ──────────────────────────────────────────────────


@router.get("")
async def list_templates(category: str = "", difficulty: str = ""):
    """策略模板列表，支持按分类和难度筛选

    Query Parameters:
        category: 分类筛选（trend | mean-reversion | arbitrage | ml | custom）
        difficulty: 难度筛选（beginner | intermediate | advanced）

    Returns:
        {"code": 0, "data": [...], "message": "ok"}
    """
    result = BUILTIN_TEMPLATES
    if category:
        result = [t for t in result if t["category"] == category]
    if difficulty:
        result = [t for t in result if t["difficulty"] == difficulty]
    return {"code": 0, "data": result, "message": "ok"}


@router.get("/{template_id}")
async def get_template(template_id: str):
    """获取模板详情

    Path Parameters:
        template_id: 模板唯一标识

    Returns:
        {"code": 0, "data": {...}, "message": "ok"}
        或 {"code": 404, "data": None, "message": "模板不存在"}
    """
    for t in BUILTIN_TEMPLATES:
        if t["id"] == template_id:
            return {"code": 0, "data": t, "message": "ok"}
    return {"code": 404, "data": None, "message": "模板不存在"}


@router.post("/{template_id}/clone")
async def clone_template(template_id: str, req: CloneRequest):
    """克隆模板为新策略

    增加模板使用计数，返回新策略 ID。

    Path Parameters:
        template_id: 源模板唯一标识

    Request Body:
        template_id: 源模板 ID
        new_strategy_name: 新策略名称

    Returns:
        {"code": 0, "data": {"new_strategy_id": "strat-xxxxxxxx"}, "message": "克隆成功"}
        或 {"code": 404, "data": None, "message": "模板不存在"}
    """
    for t in BUILTIN_TEMPLATES:
        if t["id"] == template_id:
            t["usage_count"] += 1
            new_id = f"strat-{uuid.uuid4().hex[:8]}"
            return {
                "code": 0,
                "data": {"new_strategy_id": new_id},
                "message": "克隆成功",
            }
    return {"code": 404, "data": None, "message": "模板不存在"}
