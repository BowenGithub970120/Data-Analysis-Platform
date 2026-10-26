"""回测命令处理器"""

from backend.src.apps.backtest.domain.entities import Backtest
from backend.src.apps.backtest.domain.services import BacktestService
from backend.src.apps.backtest.infrastructure.repositories import SQLAlchemyBacktestRepository

from .commands import (
    CancelBacktestCommand,
    CreateBacktestCommand,
    OptimizeBacktestCommand,
    RunBacktestCommand,
)


class BacktestCommandHandler:
    def __init__(
        self,
        repository: SQLAlchemyBacktestRepository,
        backtest_service: BacktestService,
    ):
        self._repository = repository
        self._backtest_service = backtest_service

    def handle_create_backtest(self, command: CreateBacktestCommand) -> Backtest:
        """处理创建回测命令"""
        backtest = self._backtest_service.create_backtest(
            strategy_id=command.strategy_id,
            name=command.name,
            start_date=command.start_date,
            end_date=command.end_date,
            initial_capital=command.initial_capital,
            commission=command.commission,
        )
        return self._repository.save(backtest)

    def handle_run_backtest(self, command: RunBacktestCommand) -> Backtest:
        """处理运行回测命令。

        Q-P0.7：**不再返回模拟结果**。历史实现直接写死
        ``{"total_return": 0.1, "sharpe_ratio": 1.5, "max_drawdown": 0.05}``，
        属于臆造数据（且因数值型 summary 与实体的字符串解析不兼容，实际会失败）。
        现改为委托给**唯一真实引擎** ``backtrader_engine``；
        执行参数（策略名/标的）缺失时明确拒绝，不再伪造结果。
        """
        backtest = self._repository.get_by_id(command.backtest_id)
        if not backtest:
            raise ValueError(f"回测不存在: {command.backtest_id}")

        # 使用 status.value 做字符串比较
        if backtest.status.value == "running":
            raise ValueError(f"回测正在执行中: {command.backtest_id}")

        self._backtest_service.start_backtest(backtest)
        self._repository.save(backtest)

        try:
            result = self._execute_real_backtest(backtest, command)
            self._backtest_service.complete_backtest(backtest, result)
        except Exception as e:
            self._backtest_service.fail_backtest(backtest, str(e))

        return self._repository.save(backtest)

    def _execute_real_backtest(self, backtest: Backtest, command: RunBacktestCommand) -> dict:
        """构造引擎请求并执行真实回测。"""
        from backend.src.apps.backtest.infrastructure.backtest_execution import execute_backtest_sync
        from backend.src.shared.schemas.backtest import BacktestRequest

        if not command.strategy or not command.symbol:
            raise ValueError(
                "回测执行缺少策略或标的（strategy / symbol 必填）："
                "该命令不再返回模拟结果；请通过 /api/v1/backtrader/run 提交完整回测请求"
            )

        request = BacktestRequest(
            symbol=command.symbol,
            strategy=command.strategy,
            start_date=backtest.start_date.isoformat(),
            end_date=backtest.end_date.isoformat(),
            initial_capital=backtest.initial_capital,
            commission=backtest.commission,
            period=command.period,
            data_source=command.data_source,
            asset_type=command.asset_type,
            strategy_params=command.strategy_params,
        )
        return execute_backtest_sync(request)

    def handle_cancel_backtest(self, command: CancelBacktestCommand) -> Backtest:
        """处理取消回测命令"""
        backtest = self._repository.get_by_id(command.backtest_id)
        if not backtest:
            raise ValueError(f"回测不存在: {command.backtest_id}")

        backtest.cancel()
        return self._repository.save(backtest)

    def handle_optimize_backtest(self, command: OptimizeBacktestCommand) -> Backtest:
        """处理优化回测命令。

        Q-P0.7：历史实现是**空实现**（注释写"优化逻辑（待实现）"），却原样返回
        回测实体，调用方会误以为优化已完成。现改为委托真实优化器；
        执行参数缺失时明确拒绝。
        """
        backtest = self._repository.get_by_id(command.backtest_id)
        if not backtest:
            raise ValueError(f"回测不存在: {command.backtest_id}")

        if not command.strategy or not command.symbol:
            raise ValueError(
                "参数优化缺少策略或标的（strategy / symbol 必填）："
                "该命令不再返回空结果；请通过 /api/v1/backtrader/optimize 提交完整请求"
            )

        from backend.src.apps.backtest.infrastructure.backtest_execution import build_optimization_results
        from backend.src.shared.schemas.backtest import BacktestRequest, OptimizeBacktestRequest

        base_request = BacktestRequest(
            symbol=command.symbol,
            strategy=command.strategy,
            start_date=backtest.start_date.isoformat(),
            end_date=backtest.end_date.isoformat(),
            initial_capital=backtest.initial_capital,
            commission=backtest.commission,
            period=command.period,
            data_source=command.data_source,
            asset_type=command.asset_type,
            strategy_params=command.strategy_params,
        )
        optimize_request = OptimizeBacktestRequest(
            base_request=base_request,
            param_grid=command.param_grid,
            objective=command.optimization_metric,
        )
        result = build_optimization_results(optimize_request)
        self._backtest_service.complete_backtest(backtest, result)
        return self._repository.save(backtest)
