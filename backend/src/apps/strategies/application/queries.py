"""策略研究上下文 - 查询（读操作）"""

from dataclasses import dataclass
from datetime import date


@dataclass
class GetStrategyQuery:
    """获取单个策略查询"""

    strategy_id: int


@dataclass
class ListStrategiesQuery:
    """获取策略列表查询"""

    page: int = 1
    page_size: int = 20
    status: str | None = None
    strategy_type: str | None = None
    created_by: int | None = None


@dataclass
class GetStrategySignalsQuery:
    """获取策略信号查询"""

    strategy_id: int
    start_date: date | None = None
    end_date: date | None = None
    stock_code: str | None = None


@dataclass
class GetStrategyBacktestsQuery:
    """获取策略回测历史查询"""

    strategy_id: int
    page: int = 1
    page_size: int = 10


@dataclass
class SearchStrategiesQuery:
    """搜索策略查询"""

    keyword: str
    page: int = 1
    page_size: int = 20
