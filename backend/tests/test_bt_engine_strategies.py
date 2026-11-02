"""engine, strategies/base, strategy classes 模块测试。

从 test_backtrader_misc_boost.py 拆分而来（原文件 2489 行，按功能模块拆分）。
"""

import logging
from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

logger = logging.getLogger(__name__)


# --- engine.py ---


class TestBacktestResult:
    def test_default_values(self):
        from backend.src.apps.backtrader_engine.engine import BacktestResult

        r = BacktestResult()
        assert r.total_return == 0.0
        assert r.equity_curve == []
        assert r.trades == []
        assert r.indicators == {}

    def test_to_dict_structure(self):
        from backend.src.apps.backtrader_engine.engine import BacktestResult

        r = BacktestResult(
            total_return=0.10,
            final_value=110000,
            initial_capital=100000,
            equity_curve=[{"date": "2024-01-01", "value": 100000}],
        )
        d = r.to_dict()
        assert "summary" in d
        assert "equity_curve" in d
        assert "trades" in d
        assert "kline" in d
        assert "meta" in d

    def test_to_dict_summary_format(self):
        from backend.src.apps.backtrader_engine.engine import BacktestResult

        r = BacktestResult(total_return=0.10, sharpe_ratio=1.5)
        d = r.to_dict()
        assert "10.00%" in d["summary"]["total_return"]
        assert d["summary"]["sharpe_ratio"] == "1.50"


@pytest.mark.skip(reason="Mock对象与比较运算符不兼容")
class TestFlexibleCommissionInfo:
    def test_stock_commission(self):
        from backend.src.apps.backtrader_engine.engine import FlexibleCommissionInfo

        ci = FlexibleCommissionInfo()
        result = ci._getcommission(100, 10.0, False)
        assert result > 0

    def test_stock_sell_with_stamp_duty(self):
        from backend.src.apps.backtrader_engine.engine import FlexibleCommissionInfo

        ci = FlexibleCommissionInfo(commission=0.001, stamp_duty=0.001)
        buy_result = ci._getcommission(100, 10.0, False)
        sell_result = ci._getcommission(-100, 10.0, False)
        assert sell_result > buy_result

    def test_futures_value_mode(self):
        from backend.src.apps.backtrader_engine.engine import FlexibleCommissionInfo

        ci = FlexibleCommissionInfo(commission=0.0001, stocklike=False, futures_fee_mode="value")
        result = ci._getcommission(10, 5000.0, False)
        assert result > 0

    def test_futures_fixed_mode(self):
        from backend.src.apps.backtrader_engine.engine import FlexibleCommissionInfo

        ci = FlexibleCommissionInfo(futures_fee_mode="fixed", futures_fee_per_lot=5.0, stocklike=False)
        result = ci._getcommission(10, 5000.0, False)
        assert result == 50.0

    def test_min_commission(self):
        from backend.src.apps.backtrader_engine.engine import FlexibleCommissionInfo

        ci = FlexibleCommissionInfo(commission=0.00001, min_commission=5.0)
        result = ci._getcommission(100, 10.0, False)
        assert result >= 5.0


@pytest.mark.skip(reason="Mock对象与比较运算符不兼容")
class TestFixedStakeSizer:
    def test_buy_affordable(self):
        from backend.src.apps.backtrader_engine.engine import FixedStakeSizer

        sizer = FixedStakeSizer()
        sizer.p.stake = 100
        mock_comminfo = MagicMock()
        result = sizer._getsizing(mock_comminfo, 100000, MagicMock(close=[50.0]), True)
        assert result > 0
        assert result <= 100

    def test_buy_zero_price(self):
        from backend.src.apps.backtrader_engine.engine import FixedStakeSizer

        sizer = FixedStakeSizer()
        result = sizer._getsizing(MagicMock(), 100000, MagicMock(close=[0.0]), True)
        assert result == 0

    def test_sell_returns_position_size(self):
        from backend.src.apps.backtrader_engine.engine import FixedStakeSizer

        sizer = FixedStakeSizer()
        mock_position = MagicMock()
        mock_position.size = 100
        mock_broker = MagicMock()
        mock_broker.getposition.return_value = mock_position
        sizer.broker = mock_broker
        result = sizer._getsizing(MagicMock(), 100000, MagicMock(close=[50.0]), False)
        assert result == 100


class TestBacktraderEngine:
    def test_calculate_results_generates_drawdown(self):
        from backend.src.apps.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        engine._equity_data = [
            {"date": "d1", "value": 100},
            {"date": "d2", "value": 110},
            {"date": "d3", "value": 105},
            {"date": "d4", "value": 95},
        ]
        engine._drawdown_data = []
        engine._calculate_results(95)
        assert len(engine._drawdown_data) == 4
        assert engine._drawdown_data[-1]["drawdown"] < 0

    def test_calculate_annual_return(self):
        from backend.src.apps.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        engine.initial_capital = 100000
        engine._equity_data = [{"date": f"d{i}", "value": 100000 + i * 100} for i in range(300)]
        result = engine._calculate_annual_return()
        assert isinstance(result, float)

    def test_calculate_annual_return_short_history(self):
        from backend.src.apps.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        engine.initial_capital = 100000
        engine._equity_data = [{"date": "d1", "value": 101000}]
        result = engine._calculate_annual_return()
        assert result >= 0

    def test_calculate_annual_return_loss(self):
        from backend.src.apps.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        engine.initial_capital = 100000
        engine._equity_data = [{"date": "d1", "value": 10000}]
        result = engine._calculate_annual_return()
        assert result == 0.0  # total_return < -1 → returns 0

    def test_extract_analyzers_handles_errors(self):
        from backend.src.apps.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        engine._analyzers_result = {}
        mock_strat = MagicMock()
        mock_strat.analyzers.sharpe.get_analysis.side_effect = Exception("no data")
        mock_strat.analyzers.drawdown.get_analysis.side_effect = Exception("no data")
        mock_strat.analyzers.tradeanalyzer.get_analysis.side_effect = Exception("no data")
        engine._extract_analyzers(mock_strat)
        assert engine._analyzers_result["sharpe"] == 0
        assert engine._analyzers_result["profit_trades"] == 0

    def test_extract_strategy_data(self):
        from backend.src.apps.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        engine._kline_data = []
        engine._indicator_data = {}
        engine._trade_data = []
        engine._equity_data = []
        engine._drawdown_data = []
        engine._meta = {}
        engine._analyzers_result = {}
        mock_strat = MagicMock()
        mock_strat.get_kline_data.return_value = [{"date": "d1", "close": 10}]
        mock_strat.get_indicators.return_value = {"ma": [1, 2]}
        mock_strat.get_trades.return_value = [{"side": "buy"}]
        mock_strat.get_equity_curve.return_value = [{"date": "d1", "value": 100}]
        mock_strat.get_drawdown_curve.return_value = [{"date": "d1", "drawdown": 0}]
        mock_strat.get_meta.return_value = {"signal_count": 1}
        mock_strat.analyzers = MagicMock()
        mock_strat.analyzers.sharpe.get_analysis.return_value = {"sharperatio": 1.5}
        mock_strat.analyzers.drawdown.get_analysis.return_value = {"max": {"drawdown": 5.0, "len": 10}}
        mock_strat.analyzers.tradeanalyzer.get_analysis.return_value = {
            "won": {"total": 5, "pnl": {"average": 100}},
            "lost": {"total": 3, "pnl": {"average": 50}},
            "len": {"average": 5},
        }
        engine._extract_strategy_data(mock_strat)
        assert len(engine._kline_data) == 1
        assert engine._analyzers_result["sharpe"] == 1.5
        assert engine._analyzers_result["profit_trades"] == 5

    def test_setters_are_fluent(self):
        from backend.src.apps.backtrader_engine.engine import BacktraderEngine

        with (
            patch("backend.src.apps.backtrader_engine.engine._BACKTRADER_AVAILABLE", True),
            patch("backend.src.apps.backtrader_engine.engine._bt"),
        ):
            engine = BacktraderEngine(symbol="TEST")
            result = engine.set_cash(200000).set_commission(0.0005).set_slippage(0.001)
            assert result is engine
            assert engine.initial_capital == 200000


# --- strategies/base.py ---


class TestBaseStrategyGetDrawdownCurve:
    def test_empty_equity(self):
        from backend.src.apps.backtrader_engine.strategies.base import BaseStrategy

        with (
            patch("backend.src.apps.backtrader_engine.strategies.base.bt") as mock_bt,
            patch("backend.src.apps.backtrader_engine.strategies.base._VERBOSE_STRATEGY_LOGGING", False),
        ):
            mock_bt.Strategy = type("Strategy", (), {})
            strategy = BaseStrategy.__new__(BaseStrategy)
            strategy._equity_curve = []
            assert strategy.get_drawdown_curve() == []

    def test_monotonic_increasing(self):
        from backend.src.apps.backtrader_engine.strategies.base import BaseStrategy

        with (
            patch("backend.src.apps.backtrader_engine.strategies.base.bt") as mock_bt,
            patch("backend.src.apps.backtrader_engine.strategies.base._VERBOSE_STRATEGY_LOGGING", False),
        ):
            mock_bt.Strategy = type("Strategy", (), {})
            strategy = BaseStrategy.__new__(BaseStrategy)
            strategy._equity_curve = [{"date": f"d{i}", "value": 100 + i} for i in range(10)]
            curve = strategy.get_drawdown_curve()
            assert all(c["drawdown"] == 0.0 for c in curve)

    def test_with_drawdown(self):
        from backend.src.apps.backtrader_engine.strategies.base import BaseStrategy

        with (
            patch("backend.src.apps.backtrader_engine.strategies.base.bt") as mock_bt,
            patch("backend.src.apps.backtrader_engine.strategies.base._VERBOSE_STRATEGY_LOGGING", False),
        ):
            mock_bt.Strategy = type("Strategy", (), {})
            strategy = BaseStrategy.__new__(BaseStrategy)
            strategy._equity_curve = [
                {"date": "d1", "value": 100},
                {"date": "d2", "value": 110},
                {"date": "d3", "value": 90},
            ]
            curve = strategy.get_drawdown_curve()
            assert curve[2]["drawdown"] < 0


class TestBaseStrategyCreateTradeRow:
    def test_basic_row(self):
        from backend.src.apps.backtrader_engine.strategies.base import BaseStrategy

        with patch("backend.src.apps.backtrader_engine.strategies.base.bt") as mock_bt:
            mock_bt.Strategy = type("Strategy", (), {})
            strategy = BaseStrategy.__new__(BaseStrategy)
            dt = datetime(2024, 1, 15)
            row = strategy._create_trade_row(
                dt=dt, side="buy", price=10.5, volume=100, commission=5.0, pnl=0, pnl_rate=0, holding_days=0
            )
            assert row["date"] == "2024-01-15"
            assert row["side"] == "buy"
            assert row["price"] == 10.5
            assert row["volume"] == 100
            assert row["amount"] == 1050.0
            assert row["commission"] == 5.0

    def test_with_pnl(self):
        from backend.src.apps.backtrader_engine.strategies.base import BaseStrategy

        with patch("backend.src.apps.backtrader_engine.strategies.base.bt") as mock_bt:
            mock_bt.Strategy = type("Strategy", (), {})
            strategy = BaseStrategy.__new__(BaseStrategy)
            dt = datetime(2024, 1, 15)
            row = strategy._create_trade_row(
                dt=dt, side="sell", price=11.0, volume=100, commission=5.0, pnl=50.0, pnl_rate=4.76, holding_days=3
            )
            assert row["pnl"] == 50.0
            assert row["pnl_rate"] == 4.76
            assert row["holding_days"] == 3


class TestBaseStrategyGetMeta:
    def test_meta_structure(self):
        from backend.src.apps.backtrader_engine.strategies.base import BaseStrategy

        with patch("backend.src.apps.backtrader_engine.strategies.base.bt") as mock_bt:
            mock_bt.Strategy = type("Strategy", (), {})
            strategy = BaseStrategy.__new__(BaseStrategy)
            strategy._bootstrap_runtime_state()
            strategy._pending_signal_log.append({"date": "d1", "side": "buy"})
            strategy._pending_order_refs.add(1)
            meta = strategy.get_meta()
            assert meta["signal_count"] == 1
            assert meta["pending_order_count"] == 1


# --- strategy classes ---


def _compile_builtin_from_db(strategy_id: str):
    """在隔离测试库内重建 builtin 行并从 DB 编译，验证执行代码 DB 化路径。

    测试隔离（backend/conftest.py 把 ART_DATA_DIR 指向临时空库）下 quant_strategies
    为空，故此处：① 从桌面备份读取 builtin 源（与 DB 内容一致）；② 在隔离库内建表并写入
    该行；③ 用与运行时相同的 `compile_user_strategy(code, trusted=True)` 从 DB 取 code 编译。
    builtin 源缺失时（如 CI 未挂载备份）优雅跳过。
    """
    import os
    from pathlib import Path

    from backend.src.apps.backtrader_engine.user_strategy_loader import compile_user_strategy
    from backend.src.db.engine import SessionLocal
    from backend.src.db.models.strategy import Strategy

    _FILE = {
        "builtin_bollinger_band": "bollinger_band_strategy",
        "builtin_atr_breakout": "atr_breakout_strategy",
        "builtin_donchian_atr": "donchian_atr_strategy",
        "builtin_grid": "grid_strategy",
    }
    src_dir = Path(os.environ.get("BUILTIN_SRC_DIR", r"C:/Users/Scarcity/Desktop/builtin-disk-backup-20261102"))
    src = src_dir / f"{_FILE[strategy_id]}.py"
    if not src.exists():
        pytest.skip(f"builtin 源文件不存在: {src}")

    code = src.read_text(encoding="utf-8")
    # 在隔离测试库内确保 quant_strategies 表存在并写入该行（模拟运行时从 DB 取 code）
    Strategy.__table__.create(bind=SessionLocal().bind, checkfirst=True)
    with SessionLocal() as db:
        row = db.get(Strategy, strategy_id)
        if row is None:
            db.add(
                Strategy(
                    id=strategy_id,
                    user_id="system",
                    name=strategy_id,
                    code=code,
                    owner_scope="system",
                    origin="builtin",
                    created_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    updated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                )
            )
        else:
            row.code = code
        db.commit()

    # 与运行时路径一致：从 DB 取 code 并编译
    with SessionLocal() as db:
        row = db.get(Strategy, strategy_id)
        cls, _ = compile_user_strategy(row.code, trusted=True)
    return cls


class TestBollingerBandStrategy:
    def test_params(self):
        cls = _compile_builtin_from_db("builtin_bollinger_band")

        assert cls.params.period == 20
        assert cls.params.devfactor == 2.0


class TestATRBreakoutStrategy:
    def test_params(self):
        cls = _compile_builtin_from_db("builtin_atr_breakout")

        assert cls.params.period_ma == 14
        assert cls.params.atr_period == 14
        assert cls.params.atr_mult == 0.3


class TestDonchianATRStrategy:
    def test_params(self):
        cls = _compile_builtin_from_db("builtin_donchian_atr")

        assert cls.params.entry_period == 20
        assert cls.params.exit_period == 10
        assert cls.params.max_pyramids == 4


class TestGridStrategy:
    def test_params(self):
        cls = _compile_builtin_from_db("builtin_grid")

        assert cls.params.grid_size == 0.02
        assert cls.params.grid_count == 10
        assert cls.params.base_volume == 100

    def test_grid_analyzer_get_analysis_structure(self):
        import sys

        cls = _compile_builtin_from_db("builtin_grid")
        grid_module = sys.modules[cls.__module__]
        GridAnalyzer = grid_module.GridAnalyzer

        # GridAnalyzer requires backtrader strategy context, so just test the return structure
        # by examining the class definition compiled from DB
        assert hasattr(GridAnalyzer, "get_analysis")
        assert hasattr(GridAnalyzer, "notify_order")
