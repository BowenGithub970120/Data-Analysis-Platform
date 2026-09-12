"""共享指标内核 — 与特定模块无关的纯函数指标库（ADR-031）"""

from backend.src.shared.metrics.finance_metrics import calculate_finance_metrics

__all__ = ["calculate_finance_metrics"]
