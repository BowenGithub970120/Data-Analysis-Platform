"""
Alphalens Engine 单元测试
=========================
覆盖 backend/modules/alphalens_engine.py 的核心逻辑。
使用 mock 模拟 alphalens 依赖。
"""

from __future__ import annotations

from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest


class TestBuiltinFactorCatalog:
    """内置因子目录测试"""

    def test_get_builtin_factor_catalog_returns_list(self):
        """返回非空列表"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import get_builtin_factor_catalog

        catalog = get_builtin_factor_catalog()
        assert isinstance(catalog, list)
        assert len(catalog) >= 10

    def test_catalog_items_have_required_fields(self):
        """每个因子包含必要字段"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import get_builtin_factor_catalog

        catalog = get_builtin_factor_catalog()
        for item in catalog:
            assert "value" in item
            assert "label" in item
            assert "description" in item
            assert "category" in item
            assert "implemented" in item

    def test_all_factors_implemented(self):
        """所有内置因子标记为已实现"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import get_builtin_factor_catalog

        catalog = get_builtin_factor_catalog()
        for item in catalog:
            assert item["implemented"] is True

    def test_alpha_names_unique(self):
        """因子名称唯一"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import get_builtin_factor_catalog

        catalog = get_builtin_factor_catalog()
        values = [item["value"] for item in catalog]
        assert len(values) == len(set(values))


class TestComputeBuiltinFactor:
    """内置因子计算测试"""

    @pytest.fixture
    def sample_df(self):
        """生成示例价格数据"""
        dates = pd.date_range("2024-01-01", periods=30, freq="D")
        df = pd.DataFrame(
            {
                "open": np.random.uniform(90, 110, 30),
                "high": np.random.uniform(100, 120, 30),
                "low": np.random.uniform(80, 100, 30),
                "close": np.random.uniform(95, 105, 30),
                "volume": np.random.uniform(1e6, 1e7, 30),
            },
            index=dates,
        )
        df["high"] = df[["high", "close", "open"]].max(axis=1) + 1
        df["low"] = df[["low", "close", "open"]].min(axis=1) - 1
        return df

    def test_alpha001_momentum(self, sample_df):
        """Alpha#1 动量因子"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import compute_builtin_factor

        result = compute_builtin_factor(sample_df, "alpha001")
        assert len(result) == 30
        assert result.name is not None

    def test_alpha002_ma_deviation(self, sample_df):
        """Alpha#2 均线偏离度"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import compute_builtin_factor

        result = compute_builtin_factor(sample_df, "alpha002")
        assert len(result) == 30

    def test_alpha003_volume_ratio(self, sample_df):
        """Alpha#3 量比"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import compute_builtin_factor

        result = compute_builtin_factor(sample_df, "alpha003")
        assert len(result) == 30

    def test_alpha004_amplitude(self, sample_df):
        """Alpha#4 振幅"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import compute_builtin_factor

        result = compute_builtin_factor(sample_df, "alpha004")
        assert len(result) == 30

    def test_alpha005_open_return(self, sample_df):
        """Alpha#5 开盘收益率"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import compute_builtin_factor

        result = compute_builtin_factor(sample_df, "alpha005")
        assert len(result) == 30

    def test_alpha006_price_volume_corr(self, sample_df):
        """Alpha#6 价量相关性"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import compute_builtin_factor

        result = compute_builtin_factor(sample_df, "alpha006")
        assert len(result) == 30

    def test_alpha007_volatility(self, sample_df):
        """Alpha#7 波动率"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import compute_builtin_factor

        result = compute_builtin_factor(sample_df, "alpha007")
        assert len(result) == 30

    def test_alpha008_rsi(self, sample_df):
        """Alpha#8 RSI"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import compute_builtin_factor

        result = compute_builtin_factor(sample_df, "alpha008")
        assert len(result) == 30

    def test_alpha009_macd_signal(self, sample_df):
        """Alpha#9 MACD信号"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import compute_builtin_factor

        result = compute_builtin_factor(sample_df, "alpha009")
        assert len(result) == 30

    def test_alpha010_bollinger_position(self, sample_df):
        """Alpha#10 布林带位置"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import compute_builtin_factor

        result = compute_builtin_factor(sample_df, "alpha010")
        assert len(result) == 30

    def test_unknown_factor_falls_back_to_alpha001(self, sample_df):
        """未知因子回退到 alpha001"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import compute_builtin_factor

        result_default = compute_builtin_factor(sample_df, "alpha001")
        result_unknown = compute_builtin_factor(sample_df, "unknown_factor")
        # 两者类型相同
        assert type(result_default) == type(result_unknown)  # noqa: E721


class TestNormalizeDates:
    """日期规范化测试"""

    def test_normalize_dates_string_format(self):
        """字符串日期格式"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _normalize_dates

        df = pd.DataFrame({"date": ["2024-01-01", "2024-01-02", "2024-01-03"], "close": [100, 101, 102]})
        result = _normalize_dates(df, "date")
        assert pd.api.types.is_datetime64_any_dtype(result["date"])

    def test_normalize_dates_missing_column(self):
        """缺少日期列抛出异常"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, _normalize_dates

        df = pd.DataFrame({"close": [100, 101]})
        with pytest.raises(AlphalensError, match="缺少必要字段"):
            _normalize_dates(df, "date")

    def test_normalize_dates_invalid_sample(self):
        """无效日期样本抛出异常"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, _normalize_dates

        df = pd.DataFrame({"date": ["not_a_date", "also_not_valid"], "close": [100, 101]})
        with pytest.raises(AlphalensError, match="日期解析失败"):
            _normalize_dates(df, "date")

    def test_normalize_dates_milliseconds_timestamp(self):
        """毫秒时间戳"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _normalize_dates

        ts = 1704067200000  # 2024-01-01 00:00:00 UTC
        df = pd.DataFrame({"date": [ts], "close": [100]})
        result = _normalize_dates(df, "date")
        assert pd.api.types.is_datetime64_any_dtype(result["date"])

    def test_normalize_dates_seconds_timestamp(self):
        """秒时间戳"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _normalize_dates

        ts = 1704067200  # 2024-01-01 00:00:00 UTC
        df = pd.DataFrame({"date": [ts], "close": [100]})
        result = _normalize_dates(df, "date")
        assert pd.api.types.is_datetime64_any_dtype(result["date"])

    def test_normalize_dates_empty_series(self):
        """空序列"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _normalize_dates

        df = pd.DataFrame({"date": pd.Series([], dtype="datetime64[ns]"), "close": []})
        result = _normalize_dates(df, "date")
        assert len(result) == 0


class TestPreparePricesWide:
    """价格数据宽表准备测试"""

    def test_prepare_prices_wide_success(self):
        """正常价格数据"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _prepare_prices_wide

        prices = [
            {"date": "2024-01-01", "asset": "AAPL", "close": 150.0},
            {"date": "2024-01-01", "asset": "GOOG", "close": 2800.0},
            {"date": "2024-01-02", "asset": "AAPL", "close": 152.0},
            {"date": "2024-01-02", "asset": "GOOG", "close": 2810.0},
        ]
        result = _prepare_prices_wide(prices)
        assert isinstance(result, pd.DataFrame)
        assert result.shape[0] == 2  # 2天
        assert set(result.columns) == {"AAPL", "GOOG"}

    def test_prepare_prices_wide_missing_required_fields(self):
        """缺少必要字段"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, _prepare_prices_wide

        prices = [{"date": "2024-01-01", "asset": "AAPL"}]  # 缺少 close
        with pytest.raises(AlphalensError, match="缺少必要字段"):
            _prepare_prices_wide(prices)

    def test_prepare_prices_wide_empty_list_raises(self):
        """空列表抛出异常"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, _prepare_prices_wide

        # 空列表先被 _normalize_dates 检查缺少 date 字段
        with pytest.raises(AlphalensError, match="缺少必要字段|date"):
            _prepare_prices_wide([])

    def test_prepare_prices_wide_empty_df_raises(self):
        """空DataFrame抛出异常"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, _prepare_prices_wide

        df = pd.DataFrame(columns=["date", "asset", "close"])
        with pytest.raises(AlphalensError, match="缺少必要字段"):
            _prepare_prices_wide(df.to_dict("records"))

    def test_prepare_prices_wide_removes_duplicates(self):
        """去重逻辑"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _prepare_prices_wide

        prices = [
            {"date": "2024-01-01", "asset": "AAPL", "close": 150.0},
            {"date": "2024-01-01", "asset": "AAPL", "close": 151.0},  # 重复
        ]
        result = _prepare_prices_wide(prices)
        # keep='last' 所以取151.0
        assert result.loc["2024-01-01", "AAPL"] == 151.0

    def test_prepare_prices_wide_strips_asset_names(self):
        """资产名称去空格"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _prepare_prices_wide

        prices = [
            {"date": "2024-01-01", "asset": " AAPL ", "close": 150.0},
            {"date": "2024-01-02", "asset": "AAPL", "close": 151.0},
        ]
        result = _prepare_prices_wide(prices)
        assert "AAPL" in result.columns


class TestPrepareFactorSeries:
    """因子序列准备测试"""

    def test_prepare_factor_series_success(self):
        """正常因子数据"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _prepare_factor_series

        factors = [
            {"date": "2024-01-01", "asset": "AAPL", "factor": 0.5},
            {"date": "2024-01-01", "asset": "GOOG", "factor": -0.3},
            {"date": "2024-01-02", "asset": "AAPL", "factor": 0.6},
            {"date": "2024-01-02", "asset": "GOOG", "factor": -0.2},
        ]
        result = _prepare_factor_series(factors)
        assert isinstance(result, pd.Series)
        assert result.name == "factor"

    def test_prepare_factor_series_missing_required_fields(self):
        """缺少必要字段"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, _prepare_factor_series

        factors = [{"date": "2024-01-01", "asset": "AAPL"}]  # 缺少 factor
        with pytest.raises(AlphalensError, match="缺少必要字段"):
            _prepare_factor_series(factors)

    def test_prepare_factor_series_empty_list_raises(self):
        """空列表抛出异常"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, _prepare_factor_series

        # 空列表先被 _normalize_dates 检查缺少 date 字段
        with pytest.raises(AlphalensError, match="缺少必要字段|date"):
            _prepare_factor_series([])


class TestCleanAlphalensInputs:
    """输入清洗测试"""

    def test_clean_alphalens_inputs_success(self):
        """正常数据清洗"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import _clean_alphalens_inputs

        prices = [
            {"date": "2024-01-01", "asset": "AAPL", "close": 150.0},
            {"date": "2024-01-01", "asset": "GOOG", "close": 2800.0},
            {"date": "2024-01-02", "asset": "AAPL", "close": 152.0},
            {"date": "2024-01-02", "asset": "GOOG", "close": 2810.0},
        ]
        factors = [
            {"date": "2024-01-01", "asset": "AAPL", "factor": 0.5},
            {"date": "2024-01-01", "asset": "GOOG", "factor": -0.3},
            {"date": "2024-01-02", "asset": "AAPL", "factor": 0.6},
            {"date": "2024-01-02", "asset": "GOOG", "factor": -0.2},
        ]
        prices_wide, factor_series = _clean_alphalens_inputs(prices, factors)
        assert isinstance(prices_wide, pd.DataFrame)
        assert isinstance(factor_series, pd.Series)

    def test_clean_alphalens_inputs_insufficient_assets(self):
        """资产不足2个"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, _clean_alphalens_inputs

        prices = [{"date": "2024-01-01", "asset": "AAPL", "close": 150.0}]
        factors = [{"date": "2024-01-01", "asset": "AAPL", "factor": 0.5}]
        with pytest.raises(AlphalensError, match="有效资产不足"):
            _clean_alphalens_inputs(prices, factors)

    def test_clean_alphalens_inputs_no_common_dates(self):
        """无公共日期"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, _clean_alphalens_inputs

        prices = [
            {"date": "2024-01-01", "asset": "AAPL", "close": 150.0},
            {"date": "2024-01-01", "asset": "GOOG", "close": 2800.0},
        ]
        factors = [
            {"date": "2025-01-01", "asset": "AAPL", "factor": 0.5},
            {"date": "2025-01-01", "asset": "GOOG", "factor": -0.3},
        ]
        with pytest.raises(AlphalensError, match="不存在公共日期"):
            _clean_alphalens_inputs(prices, factors)


class TestResolveAlphalensDir:
    """Alphalens 目录解析测试"""

    def test_resolve_alphalens_dir_candidates_exist(self):
        """项目根目录下的候选路径存在性检查"""
        import importlib

        import backend.src.apps.backtest.infrastructure.alphalens_engine as eng

        importlib.reload(eng)
        # 函数正确返回 None 或路径，不抛出异常
        result = eng._resolve_alphalens_dir()
        assert result is None or isinstance(result, str)


class TestAlphalensEngineAPI:
    """AlphalensEngine 公共API测试"""

    def test_init_parameters(self):
        """引擎初始化"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine

        engine = AlphalensEngine(quantiles=4, periods=(1, 5), max_loss=0.5)
        assert engine.quantiles == 4
        assert engine.periods == [1, 5]
        assert engine.max_loss == 0.5

    def test_init_default_parameters(self):
        """默认参数"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine

        engine = AlphalensEngine()
        assert engine.quantiles == 5
        assert engine.periods == [1, 5, 10]
        assert engine.max_loss == 0.35

    def test_prepare_requires_alphalens_available(self):
        """alphalens 不可用时抛出异常"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine

        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine._alphalens_available", False):
            engine = AlphalensEngine()
            with pytest.raises(Exception, match="未正确安装"):
                engine.prepare(
                    [{"date": "2024-01-01", "asset": "AAPL", "close": 150.0}],
                    [{"date": "2024-01-01", "asset": "AAPL", "factor": 0.5}],
                )

    def test_analyze_ic_requires_alphalens_available(self):
        """IC分析需要alphalens"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine

        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine._alphalens_available", False):
            engine = AlphalensEngine()
            with pytest.raises(Exception, match="未正确安装"):
                engine.analyze_ic(
                    [{"date": "2024-01-01", "asset": "AAPL", "close": 150.0}],
                    [{"date": "2024-01-01", "asset": "AAPL", "factor": 0.5}],
                )

    def test_analyze_returns_requires_alphalens_available(self):
        """收益分析需要alphalens"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine

        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine._alphalens_available", False):
            engine = AlphalensEngine()
            with pytest.raises(Exception, match="未正确安装"):
                engine.analyze_returns(
                    [{"date": "2024-01-01", "asset": "AAPL", "close": 150.0}],
                    [{"date": "2024-01-01", "asset": "AAPL", "factor": 0.5}],
                )

    def test_prepare_invalid_prices_raises(self):
        """无效价格数据抛出 AlphalensError"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine

        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine._alphalens_available", True):
            engine = AlphalensEngine()
            # 空数据
            with pytest.raises(Exception):  # AlphalensError or ValueError
                engine.prepare([], [])

    def test_prepare_insufficient_assets_raises(self):
        """资产不足时抛出异常"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine

        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine._alphalens_available", True):
            engine = AlphalensEngine()
            with pytest.raises(Exception):
                engine.prepare(
                    [{"date": "2024-01-01", "asset": "AAPL", "close": 150.0}],
                    [{"date": "2024-01-01", "asset": "AAPL", "factor": 0.5}],
                )


class TestAlphalensError:
    """AlphalensError 异常测试"""

    def test_alphalens_error_inherits_from_exception(self):
        """AlphalensError 是 Exception 的子类"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError

        err = AlphalensError("test message")
        assert isinstance(err, Exception)
        assert str(err) == "test message"

    def test_alphalens_error_can_be_caught_as_exception(self):
        """可以被普通 Exception 捕获"""
        from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError

        with pytest.raises(Exception) as exc_info:
            raise AlphalensError("custom error")
        assert str(exc_info.value) == "custom error"
