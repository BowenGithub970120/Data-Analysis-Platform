"""
Backtrader 回测 API 请求/响应模型（向后兼容）
===============================================
已迁移至 backend/models/backtest.py。
本文件保留 re-export 以维持向后兼容。
"""

from backend.src.shared.schemas.backtest import (  # noqa: F401
    BacktestHistoryRecord,
    BacktestRequest,
    BacktestResponse,
    BatchBacktestRequest,
    OptimizeBacktestRequest,
)
