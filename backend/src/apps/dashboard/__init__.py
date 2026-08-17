"""Dashboard 聚合只读层（BFF）。

此模块只读聚合 strategy/paper_trade/backtest/notification 等其他模块的实体，
无自有领域实体、无命令语义，故不设 domain/infrastructure 层。
"""

__architecture_pattern__ = "bff"
