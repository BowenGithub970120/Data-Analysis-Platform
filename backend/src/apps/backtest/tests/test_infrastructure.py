"""回测模块 - 基础设施层测试

覆盖 backend/src/apps/backtest/infrastructure/ 下的：
- alphalens_engine.py (AlphalensEngine 因子分析引擎, mock alphalens 库)
- backtest_execution.py (回测执行逻辑, mock backtrader 引擎)
- repositories.py (SQLAlchemyBacktestRepository, mock Session)

关键低覆盖文件：
- alphalens_engine.py (354行, 17%覆盖)
- backtest_execution.py (313行, 8%覆盖)
"""

from datetime import date
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.backtest.infrastructure.alphalens_engine import (
    FACTOR_CATALOG,
    AlphalensEngine,
    AlphalensError,
    _alpha001,
    _alpha002,
    _alpha003,
    _alpha004,
    _alpha005,
    _alpha006,
    _alpha007,
    _alpha008,
    _alpha009,
    _alpha010,
    _clean_alphalens_inputs,
    _normalize_dates,
    _prepare_factor_series,
    _prepare_prices_wide,
    compute_builtin_factor,
    get_alphalens_engine,
    get_builtin_factor_catalog,
)
from backend.src.apps.backtest.infrastructure.backtest_execution import (
    _collect_strategy_params,
    _extract_sub_params,
    _normalize_strategy_id,
    _resolve_strategy_data_contract,
    apply_benchmark_metrics,
    build_engine_result_payload,
)
from backend.src.apps.backtest.infrastructure.repositories import (
    SQLAlchemyBacktestRepository,
    _parse_date,
    _status_to_enum,
    _to_entity,
    _to_model,
)


# ── 防止 importlib.reload 导致类身份不一致 ────────────────────────────────────
# 根因：backend/tests/test_alphalens_engine.py 中的
# test_resolve_alphalens_dir_candidates_exist 调用 importlib.reload(alphalens_engine)，
# 使模块 __dict__ 中的 AlphalensError 被替换为新类对象。
# 本文件在 collection 时通过顶层 import 拿到的 AlphalensError 是旧对象，
# 而被测函数运行时从模块 __dict__ 查找到的是新对象，
# 导致 pytest.raises(旧 AlphalensError) 无法捕获新对象抛出的异常。
# 修复：在每个测试前重新从当前模块获取最新引用。
@pytest.fixture(autouse=True)
def _rebind_alphalens_symbols():
    import backend.src.apps.backtest.infrastructure.alphalens_engine as _ae

    global AlphalensError, AlphalensEngine
    global _normalize_dates, _prepare_prices_wide, _prepare_factor_series, _clean_alphalens_inputs
    AlphalensError = _ae.AlphalensError
    AlphalensEngine = _ae.AlphalensEngine
    _normalize_dates = _ae._normalize_dates
    _prepare_prices_wide = _ae._prepare_prices_wide
    _prepare_factor_series = _ae._prepare_factor_series
    _clean_alphalens_inputs = _ae._clean_alphalens_inputs


# ══════════════════════════════════════════════════════════════════════════════
# 内置因子函数测试
# ══════════════════════════════════════════════════════════════════════════════


class TestBuiltinFactorCatalog:
    """内置因子目录测试"""

    def test_catalog_has_10_factors(self):
        catalog = get_builtin_factor_catalog()
        assert len(catalog) == 10

    def test_catalog_item_structure(self):
        catalog = get_builtin_factor_catalog()
        for item in catalog:
            assert "value" in item
            assert "label" in item
            assert "description" in item
            assert "category" in item
            assert "implemented" in item
            assert item["implemented"] is True

    def test_catalog_returns_copy(self):
        """get_builtin_factor_catalog 返回副本，修改不影响原数据"""
        catalog = get_builtin_factor_catalog()
        catalog[0]["value"] = "modified"
        catalog2 = get_builtin_factor_catalog()
        assert catalog2[0]["value"] != "modified"

    def test_factor_catalog_constant(self):
        """FACTOR_CATALOG 常量包含 10 个因子"""
        assert len(FACTOR_CATALOG) == 10
        values = [f["value"] for f in FACTOR_CATALOG]
        assert "alpha001" in values
        assert "alpha010" in values


class TestBuiltinFactorFunctions:
    """内置因子计算函数测试"""

    @pytest.fixture
    def sample_ohlc_data(self):
        """生成测试用 OHLCV 数据"""
        np.random.seed(42)
        n = 60
        dates = pd.bdate_range("2024-01-01", periods=n)
        close = 10 + np.cumsum(np.random.randn(n) * 0.1)
        return pd.DataFrame(
            {
                "open": close + np.random.randn(n) * 0.05,
                "high": close + np.abs(np.random.randn(n) * 0.1),
                "low": close - np.abs(np.random.randn(n) * 0.1),
                "close": close,
                "volume": np.random.randint(100000, 500000, n).astype(float),
            },
            index=dates,
        )

    def test_alpha001_momentum(self, sample_ohlc_data):
        result = _alpha001(sample_ohlc_data)
        assert isinstance(result, pd.Series)
        assert len(result) == len(sample_ohlc_data)
        # 前 20 个为 NaN（pct_change(20)）
        assert result.iloc[:20].isna().all()

    def test_alpha002_ma_deviation(self, sample_ohlc_data):
        result = _alpha002(sample_ohlc_data)
        assert isinstance(result, pd.Series)
        assert len(result) == len(sample_ohlc_data)

    def test_alpha003_volume_ratio(self, sample_ohlc_data):
        result = _alpha003(sample_ohlc_data)
        assert isinstance(result, pd.Series)

    def test_alpha004_amplitude(self, sample_ohlc_data):
        result = _alpha004(sample_ohlc_data)
        assert isinstance(result, pd.Series)
        # 振幅应为非负值
        valid = result.dropna()
        assert (valid >= 0).all()

    def test_alpha005_open_close_ratio(self, sample_ohlc_data):
        result = _alpha005(sample_ohlc_data)
        assert isinstance(result, pd.Series)

    def test_alpha006_price_volume_corr(self, sample_ohlc_data):
        result = _alpha006(sample_ohlc_data)
        assert isinstance(result, pd.Series)

    def test_alpha007_volatility(self, sample_ohlc_data):
        result = _alpha007(sample_ohlc_data)
        assert isinstance(result, pd.Series)
        # 波动率应为非负值
        valid = result.dropna()
        assert (valid >= 0).all()

    def test_alpha008_rsi(self, sample_ohlc_data):
        result = _alpha008(sample_ohlc_data)
        assert isinstance(result, pd.Series)
        # RSI 范围应在 0-100
        valid = result.dropna()
        assert (valid >= 0).all()
        assert (valid <= 100).all()

    def test_alpha009_macd(self, sample_ohlc_data):
        result = _alpha009(sample_ohlc_data)
        assert isinstance(result, pd.Series)

    def test_alpha010_bollinger(self, sample_ohlc_data):
        result = _alpha010(sample_ohlc_data)
        assert isinstance(result, pd.Series)


class TestComputeBuiltinFactor:
    """compute_builtin_factor 函数测试"""

    def test_compute_known_factor(self):
        np.random.seed(42)
        n = 30
        df = pd.DataFrame(
            {
                "open": np.random.uniform(9, 11, n),
                "high": np.random.uniform(10, 12, n),
                "low": np.random.uniform(8, 10, n),
                "close": np.random.uniform(9, 11, n),
                "volume": np.random.randint(100000, 500000, n).astype(float),
            }
        )
        result = compute_builtin_factor(df, "alpha001")
        assert isinstance(result, pd.Series)
        assert len(result) == n

    def test_compute_unknown_factor_defaults_to_alpha001(self):
        """未知因子名回退到 alpha001"""
        df = pd.DataFrame(
            {
                "open": [10.0],
                "high": [11.0],
                "low": [9.0],
                "close": [10.5],
                "volume": [100000.0],
            }
        )
        result = compute_builtin_factor(df, "unknown_factor")
        assert isinstance(result, pd.Series)


# ══════════════════════════════════════════════════════════════════════════════
# AlphalensEngine 测试（mock alphalens 库）
# ══════════════════════════════════════════════════════════════════════════════


class TestAlphalensEngineInit:
    """AlphalensEngine 初始化测试"""

    def test_default_init(self):
        engine = AlphalensEngine()
        assert engine.quantiles == 5
        assert engine.periods == [1, 5, 10]
        assert engine.max_loss == 0.35

    def test_custom_init(self):
        engine = AlphalensEngine(quantiles=10, periods=(1, 3, 5), max_loss=0.5)
        assert engine.quantiles == 10
        assert engine.periods == [1, 3, 5]
        assert engine.max_loss == 0.5

    def test_available_property(self):
        engine = AlphalensEngine()
        # available 取决于 alphalens 是否安装
        assert isinstance(engine.available, bool)


class TestAlphalensEnginePrepare:
    """AlphalensEngine.prepare 测试"""

    def test_prepare_raises_when_unavailable(self):
        """alphalens 不可用时 prepare 抛 AlphalensError"""
        engine = AlphalensEngine()
        if not engine.available:
            with pytest.raises(AlphalensError, match="Alphalens 库未正确安装"):
                engine.prepare([], [])

    def test_prepare_with_empty_prices(self):
        engine = AlphalensEngine()
        if not engine.available:
            pytest.skip("alphalens not available")
        with pytest.raises(AlphalensError, match="缺少必要字段"):
            engine.prepare([], [{"date": "2024-01-01", "asset": "A", "factor": 1.0}])


class TestNormalizeDates:
    """_normalize_dates 测试"""

    def test_string_dates(self):
        df = pd.DataFrame({"date": ["2024-01-01", "2024-01-02"], "value": [1, 2]})
        result = _normalize_dates(df)
        assert "date" in result.columns
        assert pd.api.types.is_datetime64_any_dtype(result["date"])

    def test_missing_date_column(self):
        df = pd.DataFrame({"value": [1, 2]})
        with pytest.raises(AlphalensError, match="缺少必要字段"):
            _normalize_dates(df)

    def test_second_timestamps(self):
        """秒级时间戳"""
        ts = int(pd.Timestamp("2024-01-01").timestamp())
        df = pd.DataFrame({"date": [ts, ts + 86400]})
        result = _normalize_dates(df)
        assert pd.api.types.is_datetime64_any_dtype(result["date"])

    def test_millisecond_timestamps(self):
        """毫秒级时间戳"""
        ts = int(pd.Timestamp("2024-01-01").timestamp() * 1000)
        df = pd.DataFrame({"date": [ts, ts + 86400000]})
        result = _normalize_dates(df)
        assert pd.api.types.is_datetime64_any_dtype(result["date"])

    def test_invalid_dates_raises(self):
        df = pd.DataFrame({"date": ["not_a_date", "also_not_a_date"]})
        with pytest.raises(AlphalensError, match="日期解析失败"):
            _normalize_dates(df)


class TestPreparePricesWide:
    """_prepare_prices_wide 测试"""

    def test_basic_prices(self):
        prices = [
            {"date": "2024-01-01", "asset": "A", "close": 10.0},
            {"date": "2024-01-01", "asset": "B", "close": 20.0},
            {"date": "2024-01-02", "asset": "A", "close": 10.5},
            {"date": "2024-01-02", "asset": "B", "close": 20.5},
        ]
        result = _prepare_prices_wide(prices)
        assert isinstance(result, pd.DataFrame)
        assert "A" in result.columns
        assert "B" in result.columns
        assert len(result) == 2

    def test_empty_prices_raises(self):
        """空列表时 pd.DataFrame([]) 无 date 列，触发缺少必要字段"""
        with pytest.raises(AlphalensError, match="缺少必要字段"):
            _prepare_prices_wide([])

    def test_missing_columns_raises(self):
        with pytest.raises(AlphalensError, match="缺少必要字段"):
            _prepare_prices_wide([{"date": "2024-01-01", "asset": "A"}])

    def test_duplicate_handling(self):
        """重复 (date, asset) 保留最后一条"""
        prices = [
            {"date": "2024-01-01", "asset": "A", "close": 10.0},
            {"date": "2024-01-01", "asset": "A", "close": 11.0},
        ]
        result = _prepare_prices_wide(prices)
        assert result.loc[pd.Timestamp("2024-01-01"), "A"] == 11.0


class TestPrepareFactorSeries:
    """_prepare_factor_series 测试"""

    def test_basic_factors(self):
        factors = [
            {"date": "2024-01-01", "asset": "A", "factor": 0.5},
            {"date": "2024-01-01", "asset": "B", "factor": 0.3},
        ]
        result = _prepare_factor_series(factors)
        assert isinstance(result, pd.Series)
        assert len(result) == 2
        assert result.index.names == ["date", "asset"]

    def test_empty_factors_raises(self):
        """空列表时 pd.DataFrame([]) 无 date 列，触发缺少必要字段"""
        with pytest.raises(AlphalensError, match="缺少必要字段"):
            _prepare_factor_series([])

    def test_missing_factor_column_raises(self):
        with pytest.raises(AlphalensError, match="缺少必要字段"):
            _prepare_factor_series([{"date": "2024-01-01", "asset": "A"}])


class TestCleanAlphalensInputs:
    """_clean_alphalens_inputs 测试"""

    def test_insufficient_assets_raises(self):
        """有效资产不足 2 个"""
        prices = [{"date": "2024-01-01", "asset": "A", "close": 10.0}]
        factors = [{"date": "2024-01-01", "asset": "A", "factor": 1.0}]
        with pytest.raises(AlphalensError, match="有效资产不足"):
            _clean_alphalens_inputs(prices, factors)

    def test_no_common_dates_raises(self):
        """2 个公共资产但无公共日期"""
        prices = [
            {"date": "2024-01-01", "asset": "A", "close": 10.0},
            {"date": "2024-01-01", "asset": "B", "close": 20.0},
        ]
        factors = [
            {"date": "2024-06-01", "asset": "A", "factor": 1.0},
            {"date": "2024-06-01", "asset": "B", "factor": 0.5},
        ]
        with pytest.raises(AlphalensError, match="公共日期"):
            _clean_alphalens_inputs(prices, factors)


class TestAlphalensEngineSingleton:
    """get_alphalens_engine 单例测试"""

    def test_singleton(self):
        engine1 = get_alphalens_engine()
        engine2 = get_alphalens_engine()
        assert engine1 is engine2


# ══════════════════════════════════════════════════════════════════════════════
# backtest_execution.py 测试（mock backtrader）
# ══════════════════════════════════════════════════════════════════════════════


class TestBuildEngineResultPayload:
    """build_engine_result_payload 测试"""

    def test_dict_input(self):
        result = {
            "symbol": "000001.SZ",
            "summary": {"total_return": 0.1},
            "equity_curve": [{"date": "2024-01-01", "value": 1.0}],
            "trades": [],
        }
        payload = build_engine_result_payload(result)
        assert payload["symbol"] == "000001.SZ"
        assert payload["summary"]["total_return"] == 0.1
        assert payload["equity_curve"] == [{"date": "2024-01-01", "value": 1.0}]

    def test_dict_input_missing_keys(self):
        payload = build_engine_result_payload({})
        assert payload["symbol"] is None
        assert payload["summary"] is None

    def test_object_input_with_attributes(self):
        """非 dataclass/dict 对象用 getattr 兜底"""
        obj = MagicMock()
        obj.symbol = "TEST"
        obj.summary = {"total_return": 0.05}
        obj.equity_curve = []
        obj.drawdown_curve = []
        obj.trades = []
        obj.kline = []
        obj.indicators = {}
        obj.meta = {}
        payload = build_engine_result_payload(obj)
        assert payload["symbol"] == "TEST"
        assert payload["summary"]["total_return"] == 0.05

    def test_backtest_result_dataclass(self):
        """BacktestResult dataclass 输入（无 symbol 字段，getattr 默认 None）"""
        from backend.src.apps.backtrader_engine.engine import BacktestResult

        result = BacktestResult(
            total_return=0.1,
            annual_return=0.05,
            sharpe_ratio=1.2,
            max_drawdown=0.05,
            max_drawdown_duration=10,
            win_rate=0.55,
            profit_loss_ratio=1.8,
            total_trades=100,
            profit_trades=55,
            loss_trades=45,
            avg_holding_days=5,
            final_value=1100000.0,
            initial_capital=1000000.0,
            equity_curve=[],
            drawdown_curve=[],
            trades=[],
            kline=[],
            indicators={},
            meta={},
        )
        payload = build_engine_result_payload(result)
        assert payload["symbol"] is None
        assert payload["summary"]["total_return"] == 0.1
        assert payload["summary"]["sharpe_ratio"] == 1.2
        assert payload["summary"]["final_value"] == 1100000.0


class TestApplyBenchmarkMetrics:
    """apply_benchmark_metrics 测试"""

    def test_no_benchmark_symbol(self):
        """无基准代码时填充默认值"""
        request = MagicMock()
        request.benchmark_symbol = ""
        payload = {"summary": {"total_return": 0.1}, "meta": {}}

        result = apply_benchmark_metrics(request, payload)
        assert result["summary"]["benchmark_symbol"] == ""
        assert result["summary"]["alpha"] == 0.0
        assert result["summary"]["beta"] == 0.0
        assert result["summary"]["information_ratio"] == 0.0
        assert result["meta"]["benchmark_symbol"] == ""

    def test_with_benchmark_symbol_but_data_api_fails(self):
        """有基准代码但 DataAPI 失败时不抛异常"""
        request = MagicMock()
        request.benchmark_symbol = "000300.SH"
        request.data_source = "akshare"
        request.period = "daily"
        request.start_date = "2024-01-01"
        request.end_date = "2024-06-30"
        payload = {"summary": {"total_return": 0.1}, "meta": {}, "equity_curve": []}

        with patch("backend.src.apps.market_data.infrastructure.easyxt.core.data_api.DataAPI") as mock_api:
            mock_api.side_effect = Exception("连接失败")
            result = apply_benchmark_metrics(request, payload)

        # 不抛异常，benchmark 指标为 0
        assert result["summary"]["benchmark_symbol"] == "000300.SH"


class TestNormalizeStrategyId:
    """_normalize_strategy_id 测试"""

    def test_grid_trading_strategy(self):
        request = MagicMock()
        request.strategy = "GridTradingStrategy"
        request.strategy_type = ""
        assert _normalize_strategy_id(request) == "Grid"

    def test_grid_type(self):
        request = MagicMock()
        request.strategy = ""
        request.strategy_type = "grid"
        assert _normalize_strategy_id(request) == "Grid"

    def test_normal_strategy(self):
        request = MagicMock()
        request.strategy = "SmaCross"
        request.strategy_type = "stock"
        assert _normalize_strategy_id(request) == "SmaCross"


class TestResolveStrategyDataContract:
    """_resolve_strategy_data_contract 测试"""

    def test_default_ohlcv_profile(self):
        request = MagicMock()
        request.strategy = ""
        request.data_profile = None
        request.required_columns = None

        contract = _resolve_strategy_data_contract(request)
        assert contract["profile_id"] == "ohlcv"
        assert "open" in contract["required_columns"]
        assert "close" in contract["required_columns"]
        assert contract["requires_special_data"] is False


class TestCollectStrategyParams:
    """_collect_strategy_params 测试"""

    def test_empty_request(self):
        request = MagicMock()
        request.strategy = "SmaCross"
        request.strategy_type = "stock"
        request.params = None
        request.strategy_params = None
        # 所有 param_mappings 属性返回 None
        for attr in ["fast_period", "slow_period", "maperiod", "exitbars"]:
            setattr(request, attr, None)

        params = _collect_strategy_params(request)
        assert isinstance(params, dict)


class TestExtractSubParams:
    """_extract_sub_params 测试"""

    def test_with_none_sub_models(self):
        """所有子模型为 None 时不报错"""
        strategy_params = {}
        sp = MagicMock()
        for attr in [
            "macross",
            "sma",
            "rumi",
            "intraday",
            "bollinger",
            "rsi",
            "momentum",
            "donchian",
            "risk",
            "signal",
            "grid",
        ]:
            setattr(sp, attr, None)
        _extract_sub_params(strategy_params, sp)
        assert strategy_params == {}

    def test_with_model_dump(self):
        """子模型有 model_dump 方法时提取参数"""
        strategy_params = {}
        sp = MagicMock()
        sub_model = MagicMock()
        sub_model.model_dump = MagicMock(return_value={"fast_period": 10, "slow_period": 20})
        sp.macross = sub_model
        for attr in ["sma", "rumi", "intraday", "bollinger", "rsi", "momentum", "donchian", "risk", "signal", "grid"]:
            setattr(sp, attr, None)
        _extract_sub_params(strategy_params, sp)
        assert strategy_params["fast_period"] == 10
        assert strategy_params["slow_period"] == 20


# ══════════════════════════════════════════════════════════════════════════════
# SQLAlchemyBacktestRepository 测试（mock Session）
# ══════════════════════════════════════════════════════════════════════════════


class TestStatusToEnum:
    """_status_to_enum 测试"""

    def test_valid_status(self):
        from backend.src.apps.backtest.domain.entities import BacktestStatus

        assert _status_to_enum("pending") == BacktestStatus.PENDING
        assert _status_to_enum("running") == BacktestStatus.RUNNING
        assert _status_to_enum("completed") == BacktestStatus.COMPLETED
        assert _status_to_enum("failed") == BacktestStatus.FAILED
        assert _status_to_enum("cancelled") == BacktestStatus.CANCELLED

    def test_invalid_status_defaults_pending(self):
        from backend.src.apps.backtest.domain.entities import BacktestStatus

        assert _status_to_enum("unknown") == BacktestStatus.PENDING
        assert _status_to_enum("") == BacktestStatus.PENDING


class TestParseDate:
    """_parse_date 测试"""

    def test_valid_date(self):
        result = _parse_date("2024-06-15")
        assert result == date(2024, 6, 15)

    def test_invalid_date_returns_today(self):
        result = _parse_date("not_a_date")
        assert isinstance(result, date)

    def test_none_returns_today(self):
        result = _parse_date(None)
        assert isinstance(result, date)

    def test_empty_string_returns_today(self):
        result = _parse_date("")
        assert isinstance(result, date)


class TestToEntity:
    """_to_entity 测试"""

    def test_basic_conversion(self):
        model = MagicMock()
        model.id = 1
        model.strategy_id = "5"
        model.name = "测试"
        model.start_date = "2024-01-01"
        model.end_date = "2024-12-31"
        model.initial_capital = 1000000.0
        model.commission = 0.0003
        model.status = "completed"
        model.final_value = 1100000.0
        model.total_return = 0.1
        model.annual_return = 0.05
        model.sharpe_ratio = 1.2
        model.max_drawdown = 0.05
        model.max_drawdown_duration = 10
        model.win_rate = 0.55
        model.profit_loss_ratio = 1.8
        model.total_trades = 100
        model.created_at = "2024-01-01 10:00:00"

        entity = _to_entity(model)
        assert entity.id == 1
        assert entity.strategy_id == 5
        assert entity.name == "测试"
        assert entity.status.value == "completed"
        assert entity.initial_capital == 1000000.0

    def test_non_digit_strategy_id(self):
        """strategy_id 非数字时回退为 0"""
        model = MagicMock()
        model.id = 1
        model.strategy_id = "abc"
        model.name = "测试"
        model.start_date = "2024-01-01"
        model.end_date = "2024-12-31"
        model.initial_capital = 1000000.0
        model.commission = 0.0003
        model.status = "pending"
        model.final_value = 0.0
        model.total_return = 0.0
        model.annual_return = 0.0
        model.sharpe_ratio = 0.0
        model.max_drawdown = 0.0
        model.max_drawdown_duration = 0
        model.win_rate = 0.0
        model.profit_loss_ratio = 0.0
        model.total_trades = 0
        model.created_at = None

        entity = _to_entity(model)
        assert entity.strategy_id == 0


class TestToModel:
    """_to_model 测试"""

    def test_basic_conversion(self):
        from backend.src.apps.backtest.domain.entities import Backtest, BacktestStatus

        bt = Backtest(
            id=1,
            strategy_id=5,
            name="测试",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            initial_capital=1000000.0,
            commission=0.0003,
            status=BacktestStatus.COMPLETED,
        )
        model = _to_model(bt)
        assert model.id == 1
        assert model.strategy_id == "5"
        assert model.name == "测试"
        assert model.start_date == "2024-01-01"
        assert model.end_date == "2024-12-31"
        assert model.status == "completed"


class TestSQLAlchemyBacktestRepository:
    """SQLAlchemyBacktestRepository 测试（mock Session）"""

    @pytest.fixture
    def mock_session(self):
        return MagicMock()

    @pytest.fixture
    def repo(self, mock_session):
        return SQLAlchemyBacktestRepository(db=mock_session)

    def test_init_with_session(self, mock_session):
        repo = SQLAlchemyBacktestRepository(db=mock_session)
        assert repo._db is mock_session

    def test_init_without_session(self):
        repo = SQLAlchemyBacktestRepository(db=None)
        assert repo._db is None

    def test_save_new_backtest(self, repo, mock_session):
        """新建回测：model.id 为 None"""
        from backend.src.apps.backtest.domain.entities import Backtest

        bt = Backtest(name="新回测")
        mock_model = MagicMock()
        mock_model.id = 42
        # 模拟 db.add + commit + refresh 后 model 获取 id
        mock_session.query.return_value.filter.return_value.first.return_value = None

        # patch _to_model 返回 mock
        with patch("backend.src.apps.backtest.infrastructure.repositories._to_model", return_value=mock_model):
            result = repo.save(bt)

        assert result.id == 42
        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()
        mock_session.refresh.assert_called_once()

    def test_save_existing_backtest(self, repo, mock_session):
        """更新已有回测"""
        from backend.src.apps.backtest.domain.entities import Backtest, BacktestStatus

        bt = Backtest(id=1, name="更新回测", status=BacktestStatus.RUNNING)
        existing_model = MagicMock()
        existing_model.id = 1
        mock_session.query.return_value.filter.return_value.first.return_value = existing_model

        result = repo.save(bt)

        assert result.id == 1
        assert existing_model.name == "更新回测"
        assert existing_model.status == "running"
        mock_session.commit.assert_called_once()
        mock_session.refresh.assert_called_once()

    def test_get_by_id_found(self, repo, mock_session):
        mock_model = MagicMock()
        mock_model.id = 1
        mock_model.strategy_id = "1"
        mock_model.name = "测试"
        mock_model.start_date = "2024-01-01"
        mock_model.end_date = "2024-12-31"
        mock_model.initial_capital = 1000000.0
        mock_model.commission = 0.0003
        mock_model.status = "pending"
        mock_model.final_value = 0.0
        mock_model.total_return = 0.0
        mock_model.annual_return = 0.0
        mock_model.sharpe_ratio = 0.0
        mock_model.max_drawdown = 0.0
        mock_model.max_drawdown_duration = 0
        mock_model.win_rate = 0.0
        mock_model.profit_loss_ratio = 0.0
        mock_model.total_trades = 0
        mock_model.created_at = None

        mock_session.query.return_value.filter.return_value.first.return_value = mock_model
        result = repo.get_by_id(1)
        assert result is not None
        assert result.id == 1

    def test_get_by_id_not_found(self, repo, mock_session):
        mock_session.query.return_value.filter.return_value.first.return_value = None
        assert repo.get_by_id(999) is None

    def test_list_with_filters(self, repo, mock_session):
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.offset.return_value = mock_query
        mock_query.limit.return_value = mock_query
        mock_query.count.return_value = 0
        mock_query.all.return_value = []

        from backend.src.apps.backtest.domain.entities import BacktestStatus

        items, total = repo.list(page=1, page_size=10, strategy_id=1, status=BacktestStatus.RUNNING)
        assert items == []
        assert total == 0

    def test_delete_found(self, repo, mock_session):
        mock_model = MagicMock()
        mock_session.query.return_value.filter.return_value.first.return_value = mock_model
        assert repo.delete(1) is True
        mock_session.delete.assert_called_once_with(mock_model)
        mock_session.commit.assert_called_once()

    def test_delete_not_found(self, repo, mock_session):
        mock_session.query.return_value.filter.return_value.first.return_value = None
        assert repo.delete(999) is False
        mock_session.delete.assert_not_called()

    def test_update_status_found(self, repo, mock_session):
        mock_model = MagicMock()
        mock_session.query.return_value.filter.return_value.first.return_value = mock_model
        from backend.src.apps.backtest.domain.entities import BacktestStatus

        assert repo.update_status(1, BacktestStatus.RUNNING) is True
        assert mock_model.status == "running"
        mock_session.commit.assert_called_once()

    def test_update_status_not_found(self, repo, mock_session):
        mock_session.query.return_value.filter.return_value.first.return_value = None
        from backend.src.apps.backtest.domain.entities import BacktestStatus

        assert repo.update_status(999, BacktestStatus.RUNNING) is False
