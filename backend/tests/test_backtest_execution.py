"""BacktestExecution 模块测试"""


class TestBacktestExecutionModule:
    def test_module_importable(self):
        from backend.services import backtest_execution

        assert backtest_execution is not None

    def test_has_build_strategy_class(self):
        from backend.services.backtest_execution import build_strategy_class

        assert callable(build_strategy_class)
