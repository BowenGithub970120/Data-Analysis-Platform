"""回测交易上下文 - 查询"""

from dataclasses import dataclass


@dataclass
class GetBacktestQuery:
    """获取回测详情查询"""

    backtest_id: int


@dataclass
class ListBacktestsQuery:
    """获取回测列表查询"""

    page: int = 1
    page_size: int = 20
    strategy_id: int | None = None
    status: str | None = None


@dataclass
class GetBacktestTradesQuery:
    """获取回测交易记录查询"""

    backtest_id: int
    page: int = 1
    page_size: int = 50
    stock_code: str | None = None


@dataclass
class GetBacktestEquityCurveQuery:
    """获取回测权益曲线查询"""

    backtest_id: int


@dataclass
class CompareBacktestsQuery:
    """对比回测查询"""

    backtest_ids: list[int]
