"""
EasyXT API 路由入口
===================
提供所有 EasyXT 量化功能的 FastAPI 路由。

路由前缀: /api/v1/easyxt

模块拆分（2026-05-22，原 __init__.py 1433行 → 8文件）：
- helpers.py     — 客户端管理、数据源解析、运行时检测
- market.py      — 数据接口：状态、行情、K线、QMT检测
- trade.py       — 交易接口：实盘交易、高级交易、龙虎榜、资金流向、板块
- paper.py       — 模拟交易（兼容层）
- analysis.py    — 风险分析、因子计算
- derivatives.py — 期货、期权数据
- financial.py   — 财务数据、交易日历、批量下载、因子计算
"""

from fastapi import APIRouter, Depends

from backend.src.apps import ROUTER_PREFIX
from backend.src.apps.system.api.easyxt.analysis import router as analysis_router
from backend.src.apps.system.api.easyxt.derivatives import router as derivatives_router
from backend.src.apps.system.api.easyxt.financial import router as financial_router
from backend.src.apps.system.api.easyxt.market import router as market_router
from backend.src.apps.system.api.easyxt.paper import router as paper_router
from backend.src.apps.system.api.easyxt.trade import router as trade_router
from backend.src.shared.core.auth import get_current_user

router = APIRouter(prefix=f"{ROUTER_PREFIX}/easyxt", tags=["EasyXT 量化工具"], dependencies=[Depends(get_current_user)])

router.include_router(market_router)
router.include_router(trade_router)
router.include_router(paper_router)
router.include_router(analysis_router)
router.include_router(derivatives_router)
router.include_router(financial_router)

# 为向后兼容保留 get_easyxt_client 导出
from backend.src.apps.system.api.easyxt.helpers import get_easyxt_client  # noqa: E402, F401
