"""
单元测试: backend/modules/alphalens_engine.py (补充测试)

覆盖要点：
- 内置因子计算函数（_alpha001 ~ _alpha010）
- compute_builtin_factor
- _normalize_dates (各种日期格式)
- _prepare_prices_wide / _prepare_factor_series
- _clean_alphalens_inputs (错误路径)
- AlphalensEngine 初始化
- AlphalensEngine.generate_demo_data
- get_alphalens_engine 单例
- AlphalensError
- _resolve_alphalens_dir
"""

from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

# ── 内置因子计算测试 ───────────────────────────────────────────────────────


class TestBuiltinFactors:
    """测试所有10个内置因子计算函数"""

    @staticmethod
    def _make_df(n=50):
        np.random.seed(42)
        dates = pd.date_range("2024-01-01", periods=n)
        close = 10 + np.cumsum(np.random.randn(n) * 0.5)
        return pd.DataFrame(
            {
                "open": close - np.random.rand(n),
                "high": close + np.random.rand(n),
                "low": close - np.random.rand(n) * 1.5,
                "close": close,
                "volume": np.random.randint(100000, 1000000, n),
            },
            index=dates,
        )

    def test_alpha001_momentum(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _alpha001

        df = self._make_df(30)
        result = _alpha001(df)
        assert isinstance(result, pd.Series)
        assert len(result) == len(df)
        # First 20 rows should be NaN
        assert result.iloc[:20].isna().all()

    def test_alpha002_ma_deviation(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _alpha002

        df = self._make_df(20)
        result = _alpha002(df)
        assert isinstance(result, pd.Series)

    def test_alpha003_volume_ratio(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _alpha003

        df = self._make_df(20)
        result = _alpha003(df)
        assert isinstance(result, pd.Series)

    def test_alpha004_amplitude(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _alpha004

        df = self._make_df(20)
        result = _alpha004(df)
        assert isinstance(result, pd.Series)
        assert (result >= 0).all()  # amplitude should be positive

    def test_alpha005_open_close_return(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _alpha005

        df = self._make_df(20)
        result = _alpha005(df)
        assert isinstance(result, pd.Series)

    def test_alpha006_price_volume_corr(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _alpha006

        df = self._make_df(30)
        result = _alpha006(df)
        assert isinstance(result, pd.Series)

    def test_alpha007_volatility(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _alpha007

        df = self._make_df(30)
        result = _alpha007(df)
        assert isinstance(result, pd.Series)
        # Should be non-negative
        assert result.dropna().ge(0).all()

    def test_alpha008_rsi(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _alpha008

        df = self._make_df(30)
        result = _alpha008(df)
        assert isinstance(result, pd.Series)

    def test_alpha009_macd_signal(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _alpha009

        df = self._make_df(30)
        result = _alpha009(df)
        assert isinstance(result, pd.Series)

    def test_alpha010_bollinger_position(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _alpha010

        df = self._make_df(30)
        result = _alpha010(df)
        assert isinstance(result, pd.Series)


class TestComputeBuiltinFactor:
    def test_valid_factor(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import compute_builtin_factor

        np.random.seed(42)
        n = 30
        df = pd.DataFrame(
            {
                "open": np.random.rand(n) * 10,
                "high": np.random.rand(n) * 15,
                "low": np.random.rand(n) * 5,
                "close": np.random.rand(n) * 10 + 1,
                "volume": np.random.randint(100, 1000, n),
            }
        )
        result = compute_builtin_factor(df, "alpha001")
        assert isinstance(result, pd.Series)

    def test_unknown_factor_fallback(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import compute_builtin_factor

        np.random.seed(42)
        n = 30
        df = pd.DataFrame(
            {
                "open": np.random.rand(n) * 10,
                "high": np.random.rand(n) * 15,
                "low": np.random.rand(n) * 5,
                "close": np.random.rand(n) * 10 + 1,
                "volume": np.random.randint(100, 1000, n),
            }
        )
        # Unknown factor falls back to alpha001
        result = compute_builtin_factor(df, "nonexistent_factor")
        assert isinstance(result, pd.Series)


# ── _normalize_dates 测试 ─────────────────────────────────────────────────


class TestNormalizeDates:
    def test_iso_string_dates(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _normalize_dates

        df = pd.DataFrame({"date": ["2024-01-01", "2024-01-02", "2024-01-03"]})
        result = _normalize_dates(df)
        assert result["date"].dtype.name.startswith("datetime")

    def test_timestamp_seconds(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _normalize_dates

        df = pd.DataFrame({"date": [1704067200, 1704153600]})
        result = _normalize_dates(df)
        assert result["date"].isna().sum() == 0

    def test_timestamp_millis(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _normalize_dates

        df = pd.DataFrame({"date": [1704067200000, 1704153600000]})
        result = _normalize_dates(df)
        assert result["date"].isna().sum() == 0

    def test_missing_field(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, _normalize_dates

        df = pd.DataFrame({"other": [1, 2, 3]})
        with pytest.raises(AlphalensError, match="缺少必要字段"):
            _normalize_dates(df)

    def test_invalid_dates(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, _normalize_dates

        df = pd.DataFrame({"date": ["not-a-date", "also-bad"]})
        with pytest.raises(AlphalensError, match="日期解析失败"):
            _normalize_dates(df)

    def test_empty_dataframe(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _normalize_dates

        df = pd.DataFrame({"date": []})
        result = _normalize_dates(df)
        assert len(result) == 0


# ── _prepare_prices_wide 测试 ──────────────────────────────────────────────


class TestPreparePricesWide:
    def _make_prices(self, n_assets=3, n_dates=10):
        data = []
        assets = [f"{i:06d}.SZ" for i in range(1, n_assets + 1)]
        for date in pd.date_range("2024-01-01", periods=n_dates):
            for asset in assets:
                data.append({"date": str(date.date()), "asset": asset, "close": 10.0 + np.random.rand()})
        return data

    def test_valid_prices(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _prepare_prices_wide

        prices = self._make_prices()
        result = _prepare_prices_wide(prices)
        assert isinstance(result, pd.DataFrame)
        assert result.shape[0] == 10
        assert result.shape[1] == 3

    def test_empty_prices(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, _prepare_prices_wide

        with pytest.raises(AlphalensError):
            _prepare_prices_wide([])

    def test_missing_columns(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, _prepare_prices_wide

        with pytest.raises(AlphalensError, match="缺少必要字段"):
            _prepare_prices_wide([{"date": "2024-01-01", "asset": "000001.SZ"}])

    def test_single_asset(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _prepare_prices_wide

        prices = [{"date": "2024-01-01", "asset": "000001.SZ", "close": 10.0}]
        result = _prepare_prices_wide(prices)
        assert result is not None


# ── _prepare_factor_series 测试 ────────────────────────────────────────────


class TestPrepareFactorSeries:
    def test_valid_factors(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _prepare_factor_series

        data = [
            {"date": "2024-01-01", "asset": "000001.SZ", "factor": 0.5},
            {"date": "2024-01-01", "asset": "600036.SH", "factor": -0.3},
            {"date": "2024-01-02", "asset": "000001.SZ", "factor": 0.6},
        ]
        result = _prepare_factor_series(data)
        assert isinstance(result, pd.Series)
        assert len(result) == 3

    def test_empty_factors(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, _prepare_factor_series

        with pytest.raises(AlphalensError):
            _prepare_factor_series([])

    def test_missing_columns(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, _prepare_factor_series

        with pytest.raises(AlphalensError, match="缺少必要字段"):
            _prepare_factor_series([{"date": "2024-01-01", "asset": "000001.SZ"}])


# ── _clean_alphalens_inputs 测试 ───────────────────────────────────────────


class TestCleanAlphalensInputs:
    def test_valid_inputs(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _clean_alphalens_inputs

        assets = ["000001.SZ", "600036.SH"]
        data = []
        for date in pd.date_range("2024-01-01", periods=10):
            for asset in assets:
                data.append({"date": str(date.date()), "asset": asset, "close": 10.0 + np.random.rand()})

        factors = []
        for date in pd.date_range("2024-01-02", periods=9):
            for asset in assets:
                factors.append({"date": str(date.date()), "asset": asset, "factor": np.random.randn()})

        prices_wide, factor_series = _clean_alphalens_inputs(data, factors)
        assert isinstance(prices_wide, pd.DataFrame)
        assert isinstance(factor_series, pd.Series)

    def test_fewer_than_2_common_assets(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, _clean_alphalens_inputs

        prices = [{"date": "2024-01-01", "asset": "000001.SZ", "close": 10.0}]
        factors = [{"date": "2024-01-01", "asset": "000001.SZ", "factor": 0.5}]

        with pytest.raises(AlphalensError, match="有效资产不足"):
            _clean_alphalens_inputs(prices, factors)


# ── AlphalensEngine 测试 ──────────────────────────────────────────────────


class TestAlphalensEngine:
    def test_init_defaults(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine

        engine = AlphalensEngine()
        assert engine.quantiles == 5
        assert engine.periods == [1, 5, 10]
        assert engine.max_loss == 0.35

    def test_init_custom(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine

        engine = AlphalensEngine(quantiles=3, periods=(1, 5), max_loss=0.5)
        assert engine.quantiles == 3
        assert engine.periods == [1, 5]
        assert engine.max_loss == 0.5

    def test_available_property(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine

        engine = AlphalensEngine()
        # May or may not be available depending on installation
        assert isinstance(engine.available, bool)

    def test_prepare_raises_when_unavailable(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine, AlphalensError

        engine = AlphalensEngine()
        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine._alphalens_available", False):
            with pytest.raises(AlphalensError, match="未正确安装"):
                engine.prepare([], [])

    def test_analyze_ic_raises_when_unavailable(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine, AlphalensError

        engine = AlphalensEngine()
        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine._alphalens_available", False):
            with pytest.raises(AlphalensError, match="未正确安装"):
                engine.analyze_ic([], [])

    def test_analyze_returns_raises_when_unavailable(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine, AlphalensError

        engine = AlphalensEngine()
        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine._alphalens_available", False):
            with pytest.raises(AlphalensError, match="未正确安装"):
                engine.analyze_returns([], [])

    def test_analyze_turnover_raises_when_unavailable(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine, AlphalensError

        engine = AlphalensEngine()
        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine._alphalens_available", False):
            with pytest.raises(AlphalensError, match="未正确安装"):
                engine.analyze_turnover([], [])

    def test_run_full_tear_sheet_raises_when_unavailable(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine, AlphalensError

        engine = AlphalensEngine()
        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine._alphalens_available", False):
            with pytest.raises(AlphalensError, match="未正确安装"):
                engine.run_full_tear_sheet([], [])


# ── generate_demo_data 测试 ────────────────────────────────────────────────


class TestGenerateDemoData:
    def test_returns_tuples(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine

        prices, factors = AlphalensEngine.generate_demo_data(n_assets=3, n_dates=10)
        assert isinstance(prices, list)
        assert isinstance(factors, list)
        assert len(prices) > 0
        assert len(factors) > 0

    def test_prices_structure(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine

        prices, _ = AlphalensEngine.generate_demo_data(n_assets=2, n_dates=5)
        for p in prices:
            assert "date" in p
            assert "asset" in p
            assert "close" in p
            assert p["close"] > 0

    def test_factors_structure(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine

        _, factors = AlphalensEngine.generate_demo_data(n_assets=2, n_dates=5)
        for f in factors:
            assert "date" in f
            assert "asset" in f
            assert "factor" in f
            assert isinstance(f["factor"], float)


# ── get_alphalens_engine 单例测试 ──────────────────────────────────────────


class TestGetAlphalensEngine:
    def test_returns_instance(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine, get_alphalens_engine

        engine = get_alphalens_engine()
        assert isinstance(engine, AlphalensEngine)

    def test_singleton(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import get_alphalens_engine

        e1 = get_alphalens_engine()
        e2 = get_alphalens_engine()
        assert e1 is e2


# ── AlphalensError 测试 ──────────────────────────────────────────────────


class TestAlphalensError:
    def test_is_exception(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError

        err = AlphalensError("test")
        assert isinstance(err, Exception)
        assert str(err) == "test"


# ── _resolve_alphalens_dir 测试 ──────────────────────────────────────────


class TestResolveAlphalensDir:
    def test_returns_string_or_none(self):
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _resolve_alphalens_dir

        result = _resolve_alphalens_dir()
        assert result is None or isinstance(result, str)
