"""BacktestExecution 模块测试"""


class TestBacktestExecutionModule:
    def test_module_importable(self):
        from backend.src.apps.backtest.infrastructure import backtest_execution

        assert backtest_execution is not None

    def test_has_build_strategy_class(self):
        from backend.src.apps.backtest.infrastructure.backtest_execution import build_strategy_class

        assert callable(build_strategy_class)
