"""回测交易上下文 - Backtrader 引擎适配器

封装 backtrader 第三方库，提供统一的回测接口。
这是对原有 backtrader_engine 的 DDD 风格封装，不改变原有逻辑。
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)

# 尝试导入 backtrader
_BACKTRADER_AVAILABLE = False
_bt = None

try:
    import backtrader as _bt

    _BACKTRADER_AVAILABLE = True
    logger.info("[BacktraderAdapter] backtrader 已加载")
except ImportError:
    _bt = None
    logger.warning("[BacktraderAdapter] backtrader 未安装")


class BacktraderAdapter:
    """
    Backtrader 引擎适配器

    封装 backtrader 库，提供标准的回测接口。
    对应原 backtrader_engine/engine.py 的核心功能。

    Example:
        >>> adapter = BacktraderAdapter()
        >>> adapter.set_config(initial_capital=1000000, commission=0.0003)
        >>> adapter.add_data(data_feed)
        >>> adapter.add_strategy(MyStrategy, param1=value1)
        >>> result = adapter.run()
    """

    def __init__(
        self,
        initial_capital: float = 1000000.0,
        commission: float = 0.0003,
        slippage: float = 0.0,
    ):
        if not _BACKTRADER_AVAILABLE:
            raise ImportError("backtrader 未安装，请运行: pip install backtrader")

        self.initial_capital = initial_capital
        self.commission = commission
        self.slippage = slippage

        self._cerebro = None
        self._data_feeds: list[tuple[str, Any]] = []
        self._strategy_class = None
        self._strategy_params: dict[str, Any] = {}

    def set_config(
        self,
        initial_capital: float | None = None,
        commission: float | None = None,
        slippage: float | None = None,
    ) -> "BacktraderAdapter":
        """设置配置"""
        if initial_capital is not None:
            self.initial_capital = initial_capital
        if commission is not None:
            self.commission = commission
        if slippage is not None:
            self.slippage = slippage
        return self

    def add_data(self, data_feed: Any, name: str | None = None) -> "BacktraderAdapter":
        """
        添加数据源

        Args:
            data_feed: Backtrader 数据源
            name: 数据源名称

        Returns:
            self
        """
        feed_name = name or f"data{len(self._data_feeds)}"
        self._data_feeds.append((feed_name, data_feed))
        return self

    def add_strategy(self, strategy_class: type, **params) -> "BacktraderAdapter":
        """
        添加策略

        Args:
            strategy_class: Backtrader 策略类
            **params: 策略参数

        Returns:
            self
        """
        self._strategy_class = strategy_class
        self._strategy_params = params
        return self

    def run(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        """
        执行回测

        Args:
            start_date: 开始日期（可选，用于过滤数据）
            end_date: 结束日期（可选，用于过滤数据）

        Returns:
            Dict: 回测结果

        Raises:
            ImportError: backtrader 未安装
            ValueError: 未设置策略或数据源
            Exception: backtrader 运行时的其他异常
        """
        logger.info("[BacktraderAdapter] 开始执行回测")

        if not _BACKTRADER_AVAILABLE:
            error_msg = "backtrader 未安装，请运行: pip install backtrader"
            logger.error(f"[BacktraderAdapter] {error_msg}")
            raise ImportError(error_msg)

        if self._strategy_class is None:
            error_msg = "未设置策略，请先调用 add_strategy()"
            logger.error(f"[BacktraderAdapter] {error_msg}")
            raise ValueError(error_msg)

        if not self._data_feeds:
            error_msg = "未设置数据源，请先调用 add_data()"
            logger.error(f"[BacktraderAdapter] {error_msg}")
            raise ValueError(error_msg)

        try:
            # 创建 Cerebro
            logger.info(
                f"[BacktraderAdapter] 创建 Cerebro (initial_capital={self.initial_capital}, commission={self.commission})"
            )
            self._cerebro = _bt.Cerebro()
            self._cerebro.broker.setcash(self.initial_capital)

            # 设置佣金
            self._cerebro.broker.setcommission(commission=self.commission)
            logger.debug(f"[BacktraderAdapter] 设置佣金: {self.commission}")

            # 添加数据
            logger.info(f"[BacktraderAdapter] 添加 {len(self._data_feeds)} 个数据源")
            for feed_name, feed in self._data_feeds:
                self._cerebro.adddata(feed, name=feed_name)
                logger.debug(f"[BacktraderAdapter] 添加数据源: {feed_name}")

            # 添加策略
            if self._strategy_class:
                logger.info(
                    f"[BacktraderAdapter] 添加策略: {self._strategy_class.__name__}, 参数: {self._strategy_params}"
                )
                self._cerebro.addstrategy(self._strategy_class, **self._strategy_params)

            # 添加分析器
            logger.debug("[BacktraderAdapter] 添加分析器: SharpeRatio, DrawDown, Returns, TradeAnalyzer")
            self._cerebro.addanalyzer(_bt.analyzers.SharpeRatio, _name="sharpe")
            self._cerebro.addanalyzer(_bt.analyzers.DrawDown, _name="drawdown")
            self._cerebro.addanalyzer(_bt.analyzers.Returns, _name="returns")
            self._cerebro.addanalyzer(_bt.analyzers.TradeAnalyzer, _name="trades")

            # 运行
            logger.info("[BacktraderAdapter] 开始运行回测...")
            results = self._cerebro.run()
            final_value = self._cerebro.broker.getvalue()
            logger.info(f"[BacktraderAdapter] 回测完成, final_value={final_value}")

            # 提取结果
            result = self._extract_results(results, final_value)
            logger.info(f"[BacktraderAdapter] 回测结果: {result.get('summary', {})}")
            return result

        except Exception as e:
            logger.error(f"[BacktraderAdapter] 回测执行失败: {e}", exc_info=True)
            raise

    def _extract_results(self, results: list[Any], final_value: float) -> dict[str, Any]:
        """从回测结果中提取数据"""
        summary = {
            "final_value": final_value,
            "initial_capital": self.initial_capital,
            "total_return": (final_value - self.initial_capital) / self.initial_capital,
        }

        if results and len(results) > 0:
            strat = results[0]
            analyzers = getattr(strat, "analyzers", {})

            # 提取 Sharperatio
            if hasattr(strat, "analyzers"):
                sharpe = analyzers.get("sharpe")
                if sharpe and hasattr(sharpe, "get_analysis"):
                    sharpe_analysis = sharpe.get_analysis()
                    if sharpe_analysis is not None:
                        summary["sharpe_ratio"] = sharpe_analysis.get("sharperatio", 0)

        return {
            "summary": summary,
            "final_value": final_value,
        }


class BacktestEngineFactory:
    """
    回测引擎工厂

    创建不同类型的回测引擎。
    """

    @staticmethod
    def create_backtrader_engine(**kwargs) -> BacktraderAdapter:
        """创建 Backtrader 引擎"""
        return BacktraderAdapter(**kwargs)
