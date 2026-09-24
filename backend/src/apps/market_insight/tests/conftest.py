"""market_insight 模块测试夹具

设置 sys.path 并提供 mock 数据库会话等公共 fixture，
遵循 backend/tests/conftest.py 的路径设置规范。
"""

import sys

from backend.src.shared.core.paths import PROJECT_ROOT

# ── 路径设置（必须在导入任何项目模块之前）────────────────────────────────────
# backend/src/apps/market_insight/tests/conftest.py
# → parent = market_insight → src → apps → backend → 项目根目录
_project_root = PROJECT_ROOT
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

_src_path = _project_root / "backend" / "src"
if str(_src_path) not in sys.path:
    sys.path.insert(0, str(_src_path))

from unittest.mock import MagicMock

import numpy as np
import pandas as pd
import pytest

# ── Mock 数据库会话 ──────────────────────────────────────────────────────────


@pytest.fixture
def mock_session():
    """Mock SQLAlchemy session，用于避免真实数据库连接。"""
    return MagicMock()


@pytest.fixture
def mock_db(mock_session):
    """Mock 数据库依赖（兼容 backend/tests/conftest.py 命名）。"""
    yield mock_session


# ── market_insight 专用 fixture ──────────────────────────────────────────────


@pytest.fixture
def sample_model_result():
    """构造一个成功的 ModelResult 实例。"""
    from backend.src.apps.market_insight.domain.constants import ModelResult

    return ModelResult(
        model_name="autoregressive",
        forecast=12345.6,
        backtest_mape=5.2,
        backtest_mae=800.0,
        backtest_rmse=1100.0,
        predictions=pd.Series([10000, 11000, 12000], dtype=float),
        residuals=pd.Series([100, -50, 200], dtype=float),
        diagnostics={"white_noise_pass": 1},
    )


@pytest.fixture
def sample_failed_model_result():
    """构造一个失败的 ModelResult 实例。"""
    from backend.src.apps.market_insight.domain.constants import ModelResult

    return ModelResult(
        model_name="arima",
        forecast=0.0,
        backtest_mape=float(np.nan),
        backtest_mae=float(np.nan),
        backtest_rmse=float(np.nan),
        predictions=pd.Series(dtype=float),
        residuals=pd.Series(dtype=float),
        diagnostics={},
        error_message="backtest failed",
        status="failed",
    )


@pytest.fixture
def sample_monthly_df():
    """构造一个用于测试的月度数据 DataFrame。"""
    dates = pd.date_range("2022-01-01", periods=30, freq="MS")
    return pd.DataFrame(
        {
            "date": dates,
            "total_import": np.linspace(10000, 15000, 30) + np.random.RandomState(42).normal(0, 200, 30),
            "arrive_actual": np.linspace(9000, 14000, 30),
        }
    )


@pytest.fixture
def mock_runtime_config():
    """构造一个运行时配置字典。"""
    return {
        "target_col": "total_import",
        "target_label": "总计",
        "target_series_label": "总进口量",
        "min_train_size": 12,
        "seasonal_period": 12,
        "backtest_horizon": 18,
        "history_window": 18,
    }
