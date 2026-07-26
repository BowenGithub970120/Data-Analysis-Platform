"""
策略适配器模块
===============
提供第三方策略系统的迁移适配器。

包含：
- jq2qmt: 聚宽策略迁移到 QMT
"""

from backend.src.apps.market_data.infrastructure.easyxt.strategies.adapters.jq2qmt_adapter import JQ2QMTAdapter

__all__ = ["JQ2QMTAdapter"]
