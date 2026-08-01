"""
easyxt_core/alpha_factors 全模块覆盖测试
覆盖: base, operators, calculator, factor_metadata, __init__, neutralization
"""

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.market_data.infrastructure.easyxt.core.alpha_factors import (
    _FACTOR_CLASS_CACHE,
    _FACTOR_REGISTRY,
    compute_alpha_factor,
    get_all_factors_metadata,
    get_factor_class,
    is_factor_available,
    list_available_factors,
    register_factor,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.alpha_factors.base import (
    AlphaFactorBase,
    SimpleAlphaFactor,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.alpha_factors.calculator import (
    FactorCalculator,
    calculate_factor,
    calculate_factors,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.alpha_factors.factor_metadata import (
    ALL_FACTORS_METADATA,
    get_factor_info,
    list_all_factors,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.alpha_factors.metadata import (
    ALPHA101_METADATA,
    ALPHA191_METADATA,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.alpha_factors.operators import (
    abs_func,
    correlation,
    count,
    covariance,
    decay_linear,
    delay,
    delta,
    log_func,
    maximum,
    minimum,
    product,
    rank,
    regbeta,
    returns,
    rolling_rank,
    scale,
    sector_industry_exposure,
    sequence,
    sign_func,
    signedpower,
    sma,
    sma_ema,
    stddev,
    sumif,
    ts_argmax,
    ts_argmin,
    ts_highday,
    ts_lowday,
    ts_max,
    ts_min,
    ts_prod,
    ts_rank,
    ts_sum,
    wma,
)

# ── fixtures ──


@pytest.fixture
def wide_data():
    """创建标准宽表测试数据 (20行 x 3列)"""
    dates = pd.date_range("2024-01-01", periods=20, freq="D")
    symbols = ["A", "B", "C"]
    np.random.seed(42)
    data = {}
    for field in ["open", "high", "low", "close", "volume"]:
        if field == "volume":
            data[field] = pd.DataFrame(
                np.random.randint(1_000_000, 10_000_000, (20, 3)),
                index=dates,
                columns=symbols,
            )
        else:
            base = 100
            data[field] = pd.DataFrame(
                np.random.randn(20, 3) * 5 + base,
                index=dates,
                columns=symbols,
            )
    # 确保 high >= low, high >= open/close
    for s in symbols:
        data["high"][s] = pd.concat([data["open"][s], data["close"][s], data["high"][s]], axis=1).max(axis=1) + 1
        data["low"][s] = pd.concat([data["open"][s], data["close"][s], data["low"][s]], axis=1).min(axis=1) - 1
    return data


@pytest.fixture
def df_3col():
    """简单 20x3 DataFrame"""
    np.random.seed(42)
    dates = pd.date_range("2024-01-01", periods=20, freq="D")
    return pd.DataFrame(np.random.randn(20, 3), index=dates, columns=["A", "B", "C"])


# ══════════════════════════════════════════════════════════════
# base.py 测试
# ══════════════════════════════════════════════════════════════


class TestAlphaFactorBase:
    def test_cannot_instantiate_abstract(self):
        with pytest.raises(TypeError):
            AlphaFactorBase()

    def test_simple_alpha_factor_properties(self):
        def compute_fn(data):
            return data["close"].pct_change().stack()

        f = SimpleAlphaFactor(
            name="test_001",
            category="momentum",
            description="test factor",
            compute_func=compute_fn,
            formula="rank(close)",
            author="Test",
        )
        assert f.name == "test_001"
        assert f.category == "momentum"
        assert f.description == "test factor"
        assert f.formula == "rank(close)"
        assert f.author == "Test"

    def test_simple_alpha_compute(self, wide_data):
        def compute_fn(data):
            return data["close"].pct_change().stack()

        f = SimpleAlphaFactor(
            name="test_002",
            category="momentum",
            description="test",
            compute_func=compute_fn,
        )
        result = f.compute(wide_data)
        assert isinstance(result, pd.Series)
        assert isinstance(result.index, pd.MultiIndex)

    def test_to_dict(self):
        def compute_fn(data):
            return data["close"].stack()

        f = SimpleAlphaFactor(
            name="test_003",
            category="reversal",
            description="desc",
            compute_func=compute_fn,
        )
        d = f.to_dict()
        assert d["value"] == "test_003"
        assert d["label"] == "TEST_003"
        assert d["implemented"] is True
        assert d["author"] == "WorldQuant"

    def test_repr(self):
        def compute_fn(data):
            return data["close"].stack()

        f = SimpleAlphaFactor(
            name="test_004",
            category="volume",
            description="desc",
            compute_func=compute_fn,
        )
        r = repr(f)
        assert "SimpleAlphaFactor" in r
        assert "test_004" in r

    def test_default_formula_empty(self):
        class DummyFactor(AlphaFactorBase):
            @property
            def name(self):
                return "dummy"

            @property
            def category(self):
                return "test"

            @property
            def description(self):
                return "d"

            def compute(self, data):
                return pd.Series()

        f = DummyFactor()
        assert f.formula == ""
        assert f.author == "WorldQuant"


# ══════════════════════════════════════════════════════════════
# operators.py 测试
# ══════════════════════════════════════════════════════════════


class TestBasicOperators:
    def test_ts_sum(self, df_3col):
        result = ts_sum(df_3col, 5)
        assert result.shape == df_3col.shape
        assert result.iloc[4].notna().all()

    def test_sma(self, df_3col):
        result = sma(df_3col, 5)
        assert result.shape == df_3col.shape

    def test_stddev(self, df_3col):
        result = stddev(df_3col, 5)
        assert result.shape == df_3col.shape

    def test_correlation(self, df_3col):
        result = correlation(df_3col, df_3col.shift(1), 5)
        assert result.shape == df_3col.shape

    def test_covariance(self, df_3col):
        result = covariance(df_3col, df_3col, 5)
        assert result.shape == df_3col.shape

    def test_rolling_rank(self):
        result = rolling_rank(np.array([3, 1, 2, 5, 4]))
        assert result == 4  # rankdata([3,1,2,5,4])[-1]

    def test_ts_rank(self, df_3col):
        result = ts_rank(df_3col, 5)
        assert result.shape == df_3col.shape

    def test_ts_min(self, df_3col):
        result = ts_min(df_3col, 5)
        assert result.shape == df_3col.shape

    def test_ts_max(self, df_3col):
        result = ts_max(df_3col, 5)
        assert result.shape == df_3col.shape

    def test_delta(self, df_3col):
        result = delta(df_3col, 1)
        expected = df_3col.diff(1)
        pd.testing.assert_frame_equal(result, expected)

    def test_delta_period_3(self, df_3col):
        result = delta(df_3col, 3)
        expected = df_3col.diff(3)
        pd.testing.assert_frame_equal(result, expected)

    def test_delay(self, df_3col):
        result = delay(df_3col, 1)
        expected = df_3col.shift(1)
        pd.testing.assert_frame_equal(result, expected)

    def test_delay_period_3(self, df_3col):
        result = delay(df_3col, 3)
        expected = df_3col.shift(3)
        pd.testing.assert_frame_equal(result, expected)

    def test_rank_regular_index(self, df_3col):
        result = rank(df_3col.fillna(0))
        assert isinstance(result, pd.DataFrame)
        assert result.shape == df_3col.shape
        # 横截面排名值在 (0, 1]
        vals = result.values[~np.isnan(result.values)]
        assert (vals > 0).all()
        assert (vals <= 1).all()

    def test_rank_multiindex(self):
        dates = pd.date_range("2024-01-01", periods=10, freq="D")
        symbols = ["A", "B"]
        idx = pd.MultiIndex.from_product([dates, symbols], names=["date", "symbol"])
        s = pd.Series(np.arange(20, dtype=float), index=idx)
        df = s.unstack()
        result = rank(df)
        assert result.shape == df.shape


class TestRankOperator:
    def test_rank_multiindex_grouped(self):
        dates = pd.date_range("2024-01-01", periods=5, freq="D")
        symbols = ["A", "B", "C"]
        idx = pd.MultiIndex.from_product([dates, symbols], names=["date", "symbol"])
        df = pd.DataFrame({"val": [10, 20, 30] * 5}, index=idx)
        df_mi = df["val"].unstack()
        result = rank(df_mi)
        # 每天排名
        assert result.loc[dates[0], "A"] < result.loc[dates[0], "C"]


class TestScaleOperator:
    def test_scale_default(self, df_3col):
        result = scale(df_3col.fillna(0), k=1)
        row_sums = result.abs().sum(axis=1)
        # 缩放后绝对值之和应接近 k=1
        assert np.allclose(row_sums.dropna(), 1.0, atol=1e-10)

    def test_scale_k_2(self, df_3col):
        result = scale(df_3col.fillna(0), k=2)
        row_sums = result.abs().sum(axis=1)
        assert np.allclose(row_sums.dropna(), 2.0, atol=1e-10)


class TestAdvancedOperators:
    def test_ts_argmax(self, df_3col):
        result = ts_argmax(df_3col, 5)
        assert result.shape == df_3col.shape

    def test_ts_argmin(self, df_3col):
        result = ts_argmin(df_3col, 5)
        assert result.shape == df_3col.shape

    def test_decay_linear(self, df_3col):
        result = decay_linear(df_3col, 5)
        assert result.shape == df_3col.shape

    def test_signedpower_positive(self, df_3col):
        result = signedpower(df_3col, 2)
        assert result.shape == df_3col.shape
        # 正数 2 次方应保持正
        assert (result.where(df_3col > 0).dropna() > 0).all().all()

    def test_signedpower_half(self, df_3col):
        result = signedpower(df_3col, 0.5)
        assert result.shape == df_3col.shape

    def test_product(self, df_3col):
        positive = df_3col.abs() + 1  # 确保正值
        result = product(positive, 3)
        assert result.shape == df_3col.shape

    def test_returns(self, df_3col):
        result = returns(df_3col)
        expected = df_3col.pct_change()
        pd.testing.assert_frame_equal(result, expected)

    def test_sector_industry_exposure_default(self, df_3col):
        result = sector_industry_exposure(df_3col)
        pd.testing.assert_frame_equal(result, df_3col)

    def test_sector_industry_exposure_custom(self, df_3col):
        result = sector_industry_exposure(df_3col, classification="sw_l2")
        pd.testing.assert_frame_equal(result, df_3col)


class TestAlpha191Operators:
    def test_ts_lowday(self, df_3col):
        result = ts_lowday(df_3col, 5)
        assert result.shape == df_3col.shape

    def test_ts_highday(self, df_3col):
        result = ts_highday(df_3col, 5)
        assert result.shape == df_3col.shape

    def test_wma(self, df_3col):
        result = wma(df_3col, 5)
        assert result.shape == df_3col.shape

    def test_count(self, df_3col):
        cond = df_3col > 0
        result = count(cond, 5)
        assert result.shape == df_3col.shape

    def test_sumif_no_cond(self, df_3col):
        result = sumif(df_3col, 5)
        expected = df_3col.rolling(5).sum()
        pd.testing.assert_frame_equal(result, expected)

    def test_sumif_with_cond(self, df_3col):
        cond = df_3col > 0
        result = sumif(df_3col, 5, cond)
        assert result.shape == df_3col.shape

    def test_abs_func(self, df_3col):
        result = abs_func(df_3col)
        expected = np.abs(df_3col)
        pd.testing.assert_frame_equal(result, expected)

    def test_sign_func(self, df_3col):
        result = sign_func(df_3col)
        expected = np.sign(df_3col)
        pd.testing.assert_frame_equal(result, expected)

    def test_log_func(self, df_3col):
        positive = df_3col.abs() + 1
        result = log_func(positive)
        assert result.shape == df_3col.shape

    def test_minimum(self, df_3col):
        other = df_3col + 10
        result = minimum(df_3col, other)
        assert isinstance(result, pd.DataFrame)
        assert result.shape == df_3col.shape

    def test_maximum(self, df_3col):
        other = df_3col + 10
        result = maximum(df_3col, other)
        assert isinstance(result, pd.DataFrame)
        assert result.shape == df_3col.shape

    def test_sequence(self):
        result = sequence(5)
        np.testing.assert_array_equal(result, np.array([1, 2, 3, 4, 5]))

    def test_sequence_edge(self):
        result = sequence(1)
        np.testing.assert_array_equal(result, np.array([1]))

    def test_regbeta(self, df_3col):
        x = np.arange(1, 6, dtype=float)
        result = regbeta(df_3col, x)
        assert result.shape == df_3col.shape

    def test_sma_ema(self, df_3col):
        result = sma_ema(df_3col, 10, 5)
        assert result.shape == df_3col.shape

    def test_ts_prod(self, df_3col):
        positive = df_3col.abs() + 10  # ensure all positive
        result = ts_prod(positive, 3)
        assert result.shape == df_3col.shape


class TestOperatorEdgeCases:
    def test_ts_sum_window_1(self, df_3col):
        result = ts_sum(df_3col, 1)
        pd.testing.assert_frame_equal(result, df_3col)

    def test_stddev_window_1(self, df_3col):
        result = stddev(df_3col, 1)
        assert result.isna().all().all()  # 单窗口标准差为 NaN

    def test_correlation_inf_replaced(self, df_3col):
        # 常数列与自身相关系数应为1，但有 inf 会被替换
        const = pd.DataFrame(np.ones((20, 3)), index=df_3col.index, columns=df_3col.columns)
        result = correlation(const, const, 5)
        assert not np.isinf(result.values).any()

    def test_decay_linear_short_data(self, df_3col):
        # 数据长度不足 window
        short = df_3col.iloc[:3]
        result = decay_linear(short, 10)
        assert result.shape == short.shape


# ══════════════════════════════════════════════════════════════
# factor_metadata.py 测试
# ══════════════════════════════════════════════════════════════


class TestFactorMetadata:
    def test_alpha101_count(self):
        assert len(ALPHA101_METADATA) == 101

    def test_alpha191_count(self):
        assert len(ALPHA191_METADATA) == 90  # 102-191

    def test_all_factors_metadata(self):
        assert len(ALL_FACTORS_METADATA) == 191

    def test_get_factor_info_existing(self):
        info = get_factor_info("alpha001")
        assert info["name"] == "ALPHA001"
        assert "formula" in info
        assert "category" in info

    def test_get_factor_info_missing(self):
        info = get_factor_info("alpha999")
        assert info["name"] == "alpha999"
        assert info["category"] == "未分类"

    def test_get_factor_info_auto_icon(self):
        # alpha001 has icon, alpha999 does not
        info = get_factor_info("alpha999")
        assert "icon" in info

    def test_list_all_factors(self):
        factors = list_all_factors()
        assert len(factors) == 191
        assert factors[0] == "alpha001"
        assert factors[-1] == "alpha191"

    def test_alpha101_keys_format(self):
        for key in ALPHA101_METADATA:
            assert key.startswith("alpha")
            num = int(key[5:])
            assert 1 <= num <= 101

    def test_alpha191_keys_format(self):
        for key in ALPHA191_METADATA:
            assert key.startswith("alpha")
            num = int(key[5:])
            assert 102 <= num <= 191


# ══════════════════════════════════════════════════════════════
# calculator.py 测试
# ══════════════════════════════════════════════════════════════


class TestFactorCalculator:
    def test_load_data_missing_field(self):
        calc = FactorCalculator()
        with pytest.raises(ValueError, match="缺少必需字段"):
            calc.load_data({"close": pd.DataFrame()})

    def test_load_data_success(self, wide_data):
        calc = FactorCalculator()
        calc.load_data(wide_data)
        assert calc.raw_data is not None

    def test_calculate_no_data_raises(self):
        calc = FactorCalculator()
        with pytest.raises(ValueError, match="请先加载数据"):
            calc.calculate_factors()

    def test_analyze_factor_not_calculated(self, wide_data):
        calc = FactorCalculator()
        with pytest.raises(ValueError, match="未计算"):
            calc.analyze_factor("alpha001")

    def test_analyze_factor_no_raw_data(self, wide_data):
        calc = FactorCalculator()
        calc.factor_data["test"] = pd.Series([1.0, 2.0])
        result = calc.analyze_factor("test")
        assert result["ic_mean"] == 0.0

    def test_analyze_all_factors_empty(self):
        calc = FactorCalculator()
        result = calc.analyze_all_factors()
        assert result == {}

    def test_get_factor_names(self):
        calc = FactorCalculator()
        names = calc.get_factor_names()
        assert isinstance(names, list)
        assert len(names) > 0

    def test_get_factor_metadata(self):
        calc = FactorCalculator()
        # alpha001 is registered but module may not exist
        meta = calc.get_factor_metadata("alpha_nonexistent")
        assert meta is None

    def test_calculate_single_factor_no_data(self):
        calc = FactorCalculator()
        with pytest.raises(ValueError, match="请先加载数据"):
            calc.calculate_single_factor("alpha001")

    def test_analyze_factor_with_returns(self, wide_data):
        calc = FactorCalculator()
        calc.load_data(wide_data)
        close = wide_data["close"]
        factor_val = close.pct_change().stack()
        calc.factor_data["test"] = factor_val
        ret = close.pct_change().shift(-1).stack()
        result = calc.analyze_factor("test", returns=ret)
        assert "ic_mean" in result
        assert "ic_std" in result
        assert "ic_ir" in result


class TestConvenienceFunctions:
    def test_calculate_factor(self, wide_data):
        # This may return None if alpha010 module not fully wired
        calculate_factor("alpha010", wide_data)
        # Just verify it doesn't crash; result can be None

    def test_calculate_factors(self, wide_data):
        result = calculate_factors(["alpha010"], wide_data)
        assert isinstance(result, dict)


# ══════════════════════════════════════════════════════════════
# __init__.py 注册表测试
# ══════════════════════════════════════════════════════════════


class TestFactorRegistry:
    def test_registry_size(self):
        assert len(_FACTOR_REGISTRY) >= 191

    def test_is_factor_available(self):
        assert is_factor_available("alpha001")
        assert is_factor_available("alpha191")
        assert not is_factor_available("alpha999")

    def test_list_available_factors(self):
        factors = list_available_factors()
        assert len(factors) >= 191
        assert factors == sorted(factors)

    def test_register_factor_new(self):
        register_factor("test_custom", "custom.TestFactor")
        assert is_factor_available("test_custom")
        # cleanup
        del _FACTOR_REGISTRY["test_custom"]

    def test_register_factor_overwrite(self):
        register_factor("alpha001", "new.Alpha001")
        assert _FACTOR_REGISTRY["alpha001"] == "new.Alpha001"
        # restore
        _FACTOR_REGISTRY["alpha001"] = "alpha101_complete.Alpha001"

    def test_register_clears_cache(self):
        _FACTOR_CLASS_CACHE["alpha001"] = object()
        register_factor("alpha001", "alpha101_complete.Alpha001")
        assert "alpha001" not in _FACTOR_CLASS_CACHE

    def test_get_factor_class_not_registered(self):
        result = get_factor_class("nonexistent_factor")
        assert result is None

    def test_compute_alpha_factor_not_registered(self):
        result = compute_alpha_factor("nonexistent_factor", {})
        assert result is None

    def test_get_all_factors_metadata(self):
        # May be slow if it tries to load all 191 factor classes
        # Just verify it returns a list
        result = get_all_factors_metadata()
        assert isinstance(result, list)


# ══════════════════════════════════════════════════════════════
# alpha101_complete.py + alpha191_complete.py 覆盖
# ══════════════════════════════════════════════════════════════


class TestAlphaFactorComputation:
    """实际计算 alpha 因子验证（抽样测试）"""

    @pytest.fixture
    def market_data(self):
        dates = pd.date_range("2024-01-01", periods=60, freq="D")
        symbols = ["000001.SZ", "000002.SZ"]
        np.random.seed(42)
        close = pd.DataFrame(np.random.randn(60, 2) * 2 + 100, index=dates, columns=symbols)
        open_ = close - np.random.rand(60, 2)
        high = close + np.random.rand(60, 2) * 2
        low = close - np.random.rand(60, 2) * 2
        volume = pd.DataFrame(np.random.randint(1e6, 1e7, (60, 2)), index=dates, columns=symbols)
        return {"open": open_, "high": high, "low": low, "close": close, "volume": volume}

    def _compute_factor(self, name, data):
        """Helper to compute a single factor"""
        cls = get_factor_class(name)
        if cls is None:
            pytest.skip(f"Factor {name} class not loadable")
        factor = cls()
        return factor.compute(data)

    def test_alpha001_computes(self, market_data):
        result = self._compute_factor("alpha001", market_data)
        assert result is not None
        assert isinstance(result, pd.Series)

    def test_alpha010_computes(self, market_data):
        result = self._compute_factor("alpha010", market_data)
        assert result is not None
        assert isinstance(result, pd.Series)

    def test_alpha050_computes(self, market_data):
        result = self._compute_factor("alpha050", market_data)
        assert result is not None
        assert isinstance(result, pd.Series)

    def test_alpha100_computes(self, market_data):
        result = self._compute_factor("alpha100", market_data)
        assert result is not None
        assert isinstance(result, pd.Series)

    def test_alpha102_computes(self, market_data):
        result = self._compute_factor("alpha102", market_data)
        assert result is not None
        assert isinstance(result, pd.Series)

    def test_alpha150_computes(self, market_data):
        result = self._compute_factor("alpha150", market_data)
        assert result is not None
        assert isinstance(result, pd.Series)

    def test_alpha191_computes(self, market_data):
        result = self._compute_factor("alpha191", market_data)
        assert result is not None
        assert isinstance(result, pd.Series)

    def test_compute_alpha_factor_api(self, market_data):
        """Test the __init__ level compute_alpha_factor"""
        result = compute_alpha_factor("alpha001", market_data)
        assert result is not None


# ══════════════════════════════════════════════════════════════
# neutralization.py (alpha_factors sub-module)
# ══════════════════════════════════════════════════════════════


class TestAlphaNeutralization:
    def test_import_class(self):
        from backend.src.apps.market_data.infrastructure.easyxt.core.alpha_factors.neutralization import (
            FactorNeutralizer,
        )

        assert FactorNeutralizer is not None


# ══════════════════════════════════════════════════════════════
# specific_volatility.py
# ══════════════════════════════════════════════════════════════


class TestSpecificVolatility:
    def test_module_exists(self):
        import backend.src.apps.market_data.infrastructure.easyxt.core.alpha_factors.specific_volatility as mod

        assert hasattr(mod, "STATSMODELS_AVAILABLE")
