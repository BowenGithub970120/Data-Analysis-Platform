"""期货折价现货模型 - CQRS 命令"""

from __future__ import annotations

from dataclasses import dataclass

from ..domain.entities import CalculationParams


@dataclass
class CalculateCommand:
    """执行折算计算命令"""

    start_date: str  # 开始日期 YYYY-MM-DD
    end_date: str  # 结束日期 YYYY-MM-DD
    params: CalculationParams  # 计算参数（含产地、部位、百分位）
