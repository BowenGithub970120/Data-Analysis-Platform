"""
Backtrader 回测引擎
===================
封装 Backtrader，提供标准化回测接口。

Author: AI Assistant
"""

import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)

_BACKTRADER_AVAILABLE = False
_bt = None

try:
    import backtrader as _bt

    _BACKTRADER_AVAILABLE = True
    logger.info("[Backtrader] backtrader 已加载")
except ImportError:
    _bt = None
    logger.warning("[Backtrader] backtrader 未安装，请运行: pip install backtrader")


@dataclass
class BacktestResult:
    total_return: float = 0.0
    annual_return: float = 0.0
    sharpe_ratio: float = 0.0
    max_drawdown: float = 0.0
    max_drawdown_duration: int = 0
    win_rate: float = 0.0
    profit_loss_ratio: float = 0.0
    total_trades: int = 0
    profit_trades: int = 0
    loss_trades: int = 0
    avg_holding_days: float = 0.0
    final_value: float = 0.0
    initial_capital: float = 0.0
    equity_curve: list[dict] = field(default_factory=list)
    drawdown_curve: list[dict] = field(default_factory=list)
    trades: list[dict] = field(default_factory=list)
    indicators: dict[str, list] = field(default_factory=dict)
    kline: list[dict] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "summary": {
                "total_return": f"{self.total_return * 100:.2f}%",
                "annual_return": f"{self.annual_return * 100:.2f}%",
                "sharpe_ratio": f"{self.sharpe_ratio:.2f}",
                "max_drawdown": f"{self.max_drawdown * 100:.2f}%",
                "max_drawdown_duration": self.max_drawdown_duration,
                "win_rate": f"{self.win_rate * 100:.2f}%",
                "profit_loss_ratio": f"{self.profit_loss_ratio:.2f}",
                "total_trades": self.total_trades,
                "profit_trades": self.profit_trades,
                "loss_trades": self.loss_trades,
                "avg_holding_days": f"{self.avg_holding_days:.1f}",
                "final_value": f"¥{self.final_value:,.2f}",
                "initial_capital": f"¥{self.initial_capital:,.2f}",
            },
            "equity_curve": self.equity_curve,
            "drawdown_curve": self.drawdown_curve,
            "trades": self.trades,
            "indicators": self.indicators,
            "kline": self.kline,
            "meta": self.meta,
        }


class FlexibleCommissionInfo(_bt.CommInfoBase):
    params = dict(
        commission=0.001,
        stamp_duty=0.0,
        stocklike=True,
        commtype=None,
        percabs=True,
        margin=None,
        mult=1.0,
        min_commission=0.0,
        futures_fee_mode="value",
        futures_fee_per_lot=0.0,
    )

    def _getcommission(self, size, price, pseudoexec):
        amount = abs(size) * price * float(self.p.mult or 1.0)
        if not self.p.stocklike:
            if self.p.futures_fee_mode == "fixed":
                return abs(size) * float(self.p.futures_fee_per_lot or self.p.commission or 0.0)
            return amount * float(self.p.commission or 0.0)

        base_commission = amount * float(self.p.commission or 0.0)
        base_commission = max(base_commission, float(self.p.min_commission or 0.0)) if amount > 0 else 0.0
        if size < 0 and self.p.stamp_duty:
            base_commission += amount * float(self.p.stamp_duty)
        return base_commission


class FixedStakeSizer(_bt.Sizer):
    params = dict(stake=1)

    def _getsizing(self, comminfo, cash, data, isbuy):
        stake = int(self.p.stake or 1)
        if not isbuy:
            position = self.broker.getposition(data)
            return abs(int(position.size)) if position and position.size else 0
        if stake <= 0:
            return 0
        price = float(data.close[0] or 0)
        if price <= 0:
            return 0
        affordable = int(cash // price)
        return max(0, min(stake, affordable if affordable > 0 else 0))


class BacktraderEngine:
    def __init__(
        self,
        symbol: str,
        initial_capital: float = 100000.0,
        commission: float = 0.001,
        slippage: float = 0.0,
        execution_mode: str = "default",
        broker_options: dict[str, Any] | None = None,
        commission_options: dict[str, Any] | None = None,
    ):
        if not _BACKTRADER_AVAILABLE:
            raise ImportError("backtrader 未安装，请运行: pip install backtrader")

        self.symbol = symbol
        self.initial_capital = initial_capital
        self.commission = commission
        self.slippage = slippage
        self.execution_mode = execution_mode
        self.broker_options = broker_options or {}
        self.commission_options = commission_options or {}

        self._cerebro = None
        self._data_feeds: list[tuple[str, Any]] = []
        self._strategy_class = None
        self._strategy_params = {}
        self._strategy_instance = None

        self._equity_data: list[dict[str, Any]] = []
        self._drawdown_data: list[dict[str, Any]] = []
        self._trade_data: list[dict[str, Any]] = []
        self._indicator_data: dict[str, list] = {}
        self._kline_data: list[dict[str, Any]] = []
        self._analyzers_result: dict[str, Any] = {}
        self._meta: dict[str, Any] = {}

    def set_cash(self, cash: float) -> "BacktraderEngine":
        self.initial_capital = cash
        return self

    def set_commission(self, commission: float) -> "BacktraderEngine":
        self.commission = commission
        return self

    def set_slippage(self, slippage: float) -> "BacktraderEngine":
        self.slippage = slippage
        return self

    def add_strategy(self, strategy_class, **params):
        self._strategy_class = strategy_class
        self._strategy_params = params
        return self

    @staticmethod
    def _wrap_strategy_with_runtime_state(strategy_class):
        class StrategyWithRuntimeState(strategy_class):
            def __new__(cls, *args, **kwargs):
                obj = super().__new__(cls)
                defaults = {
                    "trades": [],
                    "_buy_price": 0,
                    "_buy_date": None,
                    "_buy_volume": 0,
                    "_kline_data": [],
                    "_indicator_data": {},
                    "_equity_curve": [],
                    "_drawdown_curve": [],
                    "_initial_cash": None,
                    "_data_count": 0,
                }
                for key, value in defaults.items():
                    setattr(obj, key, value.copy() if isinstance(value, list | dict) else value)
                return obj

        StrategyWithRuntimeState.__name__ = strategy_class.__name__
        StrategyWithRuntimeState.__qualname__ = strategy_class.__qualname__
        StrategyWithRuntimeState.__module__ = strategy_class.__module__
        return StrategyWithRuntimeState

    def add_data(self, data_feed, name: str | None = None) -> "BacktraderEngine":
        feed_name = name or f"data{len(self._data_feeds)}"
        self._data_feeds.append((feed_name, data_feed))
        return self

    def run(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> BacktestResult:
        if not _BACKTRADER_AVAILABLE:
            raise ImportError("backtrader 未安装")
        if self._strategy_class is None:
            raise ValueError("未设置策略，请先调用 add_strategy()")
        if not self._data_feeds:
            raise ValueError("未设置数据源，请先调用 add_data()")

        try:
            self._cerebro = _bt.Cerebro(cheat_on_open=self.execution_mode == "cheat_on_open")
            self._cerebro.broker.setcash(self.initial_capital)
            self._cerebro.addsizer(FixedStakeSizer, stake=1)
            self._apply_commission_settings()
            self._apply_execution_settings()
            self._apply_liquidity_settings()
            self._apply_slippage_settings()

            for feed_name, feed in self._data_feeds:
                self._cerebro.adddata(feed, name=feed_name)

            strategy_with_state = self._wrap_strategy_with_runtime_state(self._strategy_class)
            self._strategy_instance = self._cerebro.addstrategy(strategy_with_state, **self._strategy_params)
            self._setup_analyzers()
            self._cerebro.broker.getvalue()
            results = self._cerebro.run()

            if results and len(results) > 0:
                strat = results[0]
                self._extract_strategy_data(strat)

            final_value = self._cerebro.broker.getvalue()
            self._calculate_results(final_value)

            return BacktestResult(
                total_return=(final_value - self.initial_capital) / self.initial_capital,
                annual_return=self._calculate_annual_return(),
                sharpe_ratio=self._analyzers_result.get("sharpe", 0),
                max_drawdown=self._analyzers_result.get("max_drawdown", 0),
                max_drawdown_duration=self._analyzers_result.get("max_drawdown_duration", 0),
                win_rate=self._analyzers_result.get("win_rate", 0),
                profit_loss_ratio=self._analyzers_result.get("profit_loss_ratio", 0),
                total_trades=len(self._trade_data),
                profit_trades=self._analyzers_result.get("profit_trades", 0),
                loss_trades=self._analyzers_result.get("loss_trades", 0),
                avg_holding_days=self._analyzers_result.get("avg_holding_days", 0),
                final_value=final_value,
                initial_capital=self.initial_capital,
                equity_curve=self._equity_data,
                drawdown_curve=self._drawdown_data,
                trades=self._trade_data,
                indicators=self._indicator_data,
                kline=self._kline_data,
                meta=self._meta,
            )
        except Exception as e:
            logger.error(f"[Backtrader] 回测执行失败: {e}")
            raise

    def _setup_analyzers(self):
        self._cerebro.addanalyzer(_bt.analyzers.SharpeRatio, riskfreerate=0.03, annualize=True, _name="sharpe")
        self._cerebro.addanalyzer(_bt.analyzers.DrawDown, _name="drawdown")
        self._cerebro.addanalyzer(_bt.analyzers.Returns, _name="returns")
        self._cerebro.addanalyzer(_bt.analyzers.TradeAnalyzer, _name="tradeanalyzer")

    def _apply_commission_settings(self):
        template = str(self.commission_options.get("template", "stock_a_share"))
        stamp_duty = float(self.commission_options.get("stamp_duty", 0.0) or 0.0)
        min_commission = float(self.commission_options.get("min_commission", 0.0) or 0.0)
        mult = float(self.commission_options.get("mult", 1.0) or 1.0)
        futures_fee_mode = str(self.commission_options.get("futures_fee_mode", "value"))
        futures_fee_per_lot = float(self.commission_options.get("futures_fee_per_lot", 0.0) or 0.0)
        stocklike = template in ("stock_a_share", "custom") and futures_fee_mode != "fixed"
        if template == "futures_value":
            stocklike = False
            futures_fee_mode = "value"
        elif template == "futures_fixed":
            stocklike = False
            futures_fee_mode = "fixed"
        elif (
            template == "custom"
            and futures_fee_mode in ("value", "fixed")
            and self.commission_options.get("asset_type") == "futures"
        ):
            stocklike = False

        comminfo = FlexibleCommissionInfo(
            commission=self.commission,
            stamp_duty=stamp_duty,
            stocklike=stocklike,
            mult=mult,
            min_commission=min_commission,
            futures_fee_mode=futures_fee_mode,
            futures_fee_per_lot=futures_fee_per_lot,
        )
        self._cerebro.broker.addcommissioninfo(comminfo)
        self._meta.setdefault("commission_template", template)
        self._meta.setdefault(
            "commission_config",
            {
                "template": template,
                "commission": self.commission,
                "stamp_duty": stamp_duty,
                "min_commission": min_commission,
                "futures_fee_mode": futures_fee_mode,
                "futures_fee_per_lot": futures_fee_per_lot,
                "mult": mult,
            },
        )

    def _apply_execution_settings(self):
        if self.execution_mode == "cheat_on_close":
            self._cerebro.broker.set_coc(True)
        if self.execution_mode == "cheat_on_open":
            self._cerebro.broker.set_coo(True)

    def _apply_slippage_settings(self):
        mode = self.broker_options.get("slippage_mode", "none")
        value = float(self.broker_options.get("slippage_value", 0) or 0)
        kwargs = {
            "slip_open": bool(self.broker_options.get("slip_open", True)),
            "slip_match": bool(self.broker_options.get("slip_match", True)),
            "slip_out": bool(self.broker_options.get("slip_out", False)),
            "slip_limit": bool(self.broker_options.get("slip_limit", True)),
        }
        if value <= 0 or mode == "none":
            return
        if mode == "fixed":
            self._cerebro.broker.set_slippage_fixed(fixed=value, **kwargs)
            return
        self._cerebro.broker.set_slippage_perc(perc=value, **kwargs)

    def _apply_liquidity_settings(self):
        mode = self.broker_options.get("liquidity_limit_mode", "none")
        value = float(self.broker_options.get("liquidity_limit_value", 0) or 0)
        minmov = float(self.broker_options.get("liquidity_minmov", 0.01) or 0.01)
        if mode == "fixed_size" and value > 0:
            self._cerebro.broker.set_filler(_bt.broker.fillers.FixedSize(size=int(value)))
        elif mode == "bar_percent" and value > 0:
            self._cerebro.broker.set_filler(_bt.broker.fillers.FixedBarPerc(perc=value))
        elif mode == "bar_point_percent" and value > 0:
            self._cerebro.broker.set_filler(_bt.broker.fillers.BarPointPerc(minmov=minmov, perc=value))

    def _extract_strategy_data(self, strat):
        self._ensure_strategy_runtime_state(strat)
        if hasattr(strat, "get_kline_data"):
            self._kline_data = strat.get_kline_data()
        if hasattr(strat, "get_indicators"):
            self._indicator_data = strat.get_indicators()
        if hasattr(strat, "get_trades"):
            self._trade_data = strat.get_trades()
        if hasattr(strat, "get_equity_curve"):
            self._equity_data = strat.get_equity_curve()
        if hasattr(strat, "get_drawdown_curve"):
            self._drawdown_data = strat.get_drawdown_curve()
        if hasattr(strat, "get_meta"):
            self._meta = strat.get_meta()
        self._extract_analyzers(strat)

    def _ensure_strategy_runtime_state(self, strat):
        defaults = {
            "trades": [],
            "_buy_price": 0,
            "_buy_date": None,
            "_buy_volume": 0,
            "_kline_data": [],
            "_indicator_data": {},
            "_equity_curve": [],
            "_drawdown_curve": [],
            "_initial_cash": None,
            "_data_count": 0,
        }
        for key, value in defaults.items():
            if not hasattr(strat, key):
                setattr(strat, key, value.copy() if isinstance(value, list | dict) else value)

    def _extract_analyzers(self, strat):
        try:
            sharpe = strat.analyzers.sharpe.get_analysis()
            self._analyzers_result["sharpe"] = sharpe.get("sharperatio", 0) or 0
        except Exception as _exc:
            logger.exception("Suppressed error in engine")
            self._analyzers_result["sharpe"] = 0

        try:
            dd = strat.analyzers.drawdown.get_analysis()
            self._analyzers_result["max_drawdown"] = (dd.get("max", {}) or {}).get("drawdown", 0) / 100
            self._analyzers_result["max_drawdown_duration"] = (dd.get("max", {}) or {}).get("len", 0)
        except Exception as _exc:
            logger.exception("Suppressed error in engine")
            self._analyzers_result["max_drawdown"] = 0
            self._analyzers_result["max_drawdown_duration"] = 0

        try:
            ta = strat.analyzers.tradeanalyzer.get_analysis()
            won = ((ta.get("won") or {}).get("total")) or 0
            lost = ((ta.get("lost") or {}).get("total")) or 0
            total = won + lost
            self._analyzers_result["profit_trades"] = won
            self._analyzers_result["loss_trades"] = lost
            self._analyzers_result["win_rate"] = won / total if total > 0 else 0
            won_pnl = (((ta.get("won") or {}).get("pnl") or {}).get("average")) or 0
            lost_pnl = abs((((ta.get("lost") or {}).get("pnl") or {}).get("average")) or 0)
            self._analyzers_result["profit_loss_ratio"] = won_pnl / lost_pnl if lost_pnl > 0 else 0
            avg_len = ((ta.get("len") or {}).get("average")) or 0
            self._analyzers_result["avg_holding_days"] = avg_len
        except Exception as _exc:
            logger.exception("Suppressed error in engine")
            self._analyzers_result["profit_trades"] = 0
            self._analyzers_result["loss_trades"] = 0
            self._analyzers_result["win_rate"] = 0
            self._analyzers_result["profit_loss_ratio"] = 0
            self._analyzers_result["avg_holding_days"] = 0

    def _calculate_results(self, final_value: float):
        if not self._drawdown_data and self._equity_data:
            peak = self._equity_data[0]["value"]
            for point in self._equity_data:
                peak = max(peak, point["value"])
                self._drawdown_data.append(
                    {"date": point["date"], "drawdown": round((point["value"] - peak) / peak * 100 if peak else 0, 2)}
                )

    def _calculate_annual_return(self) -> float:
        if len(self._equity_data) < 2:
            return 0.0
        total_return = (self._equity_data[-1]["value"] - self.initial_capital) / self.initial_capital
        years = max(len(self._equity_data) / 252, 1 / 252)
        return ((1 + total_return) ** (1 / years) - 1) if total_return > -1 else 0.0


def run_backtest(*args, **kwargs):
    engine = BacktraderEngine(*args, **kwargs)
    return engine.run()
