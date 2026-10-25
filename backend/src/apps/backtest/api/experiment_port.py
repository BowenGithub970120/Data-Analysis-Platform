"""
回测实验公共 Port — 跨 app 模块调用入口（workflow 等编排层）
============================================================

真正实现位于 backend.src.apps.backtest.infrastructure.experiment/*。
本模块暴露为 backtest app 的 api/ 公共面。
"""

from backend.src.apps.backtest.infrastructure.experiment.backtrader_adapter import (  # noqa: F401
    BacktraderAdapter,
)
