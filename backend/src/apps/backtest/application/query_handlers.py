"""回测查询处理器"""

from backend.src.apps.backtest.domain.entities import Backtest
from backend.src.apps.backtest.infrastructure.repositories import SQLAlchemyBacktestRepository

from .queries import (
    CompareBacktestsQuery,
    GetBacktestEquityCurveQuery,
    GetBacktestQuery,
    GetBacktestTradesQuery,
    ListBacktestsQuery,
)


class BacktestQueryHandler:
    """回测查询处理器"""

    def __init__(self, repository: SQLAlchemyBacktestRepository):
        self._repository = repository

    def handle_get_backtest(self, query: GetBacktestQuery) -> Backtest | None:
        """处理获取回测详情查询"""
        return self._repository.get_by_id(query.backtest_id)

    def handle_list_backtests(self, query: ListBacktestsQuery) -> tuple[list[Backtest], int]:
        """处理获取回测列表查询"""
        # 转换 status 字符串为 BacktestStatus 枚举
        status_enum = None
        if query.status:
            from backend.src.apps.backtest.domain.entities import BacktestStatus

            try:
                status_enum = BacktestStatus(query.status)
            except ValueError:
                raise ValueError(f"无效的状态: {query.status}") from None

        return self._repository.list(
            page=query.page,
            page_size=query.page_size,
            strategy_id=query.strategy_id,
            status=status_enum,
        )

    def handle_get_backtest_trades(self, query: GetBacktestTradesQuery) -> list[dict]:
        """处理获取回测交易记录查询"""
        backtest = self._repository.get_by_id(query.backtest_id)
        if not backtest or not backtest.result:
            return []

        trades = backtest.result.get("trades", [])
        # 分页逻辑
        start = (query.page - 1) * query.page_size
        end = start + query.page_size
        return trades[start:end]

    def handle_get_backtest_equity_curve(self, query: GetBacktestEquityCurveQuery) -> list[dict]:
        """处理获取回测权益曲线查询"""
        backtest = self._repository.get_by_id(query.backtest_id)
        if not backtest or not backtest.result:
            return []

        return backtest.result.get("equity_curve", [])

    def handle_compare_backtests(self, query: CompareBacktestsQuery) -> list[dict]:
        """处理对比回测查询"""
        results = []
        for backtest_id in query.backtest_ids:
            backtest = self._repository.get_by_id(backtest_id)
            if backtest:
                results.append(
                    {
                        "id": backtest.id,
                        "name": backtest.name,
                        "total_return": backtest.total_return,
                        "sharpe_ratio": backtest.sharpe_ratio,
                        "max_drawdown": backtest.max_drawdown,
                    }
                )
        return results
