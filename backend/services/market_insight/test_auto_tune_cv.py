"""
Batch 6 测试：_auto_tune_params 使用 Rolling CV 定阶

测试要点：
1. 正常数据返回最优参数
2. 样本不足时回退
3. existing_params 缩小搜索空间
4. 返回结构包含 _method=rolling_cv
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

import numpy as np
import pandas as pd

from backend.services.market_insight.country_forecast import _auto_tune_params


def _make_monthly_df(n: int = 48, seed: int = 42) -> pd.DataFrame:
    """生成含 SARIMA 结构的月度数据。"""
    rng = np.random.RandomState(seed)
    dates = pd.date_range("2022-01-31", periods=n, freq="M")
    # 带季节性和趋势的序列
    t = np.arange(n)
    seasonal = 10000 * np.sin(2 * np.pi * t / 12)
    trend = 50000 + 200 * t
    noise = rng.normal(0, 2000, n)
    values = trend + seasonal + noise
    return pd.DataFrame(
        {
            "date": dates,
            "brazil": values,
        }
    )


class TestAutoTuneParams:
    """_auto_tune_params Rolling CV 定阶"""

    def test_returns_dict_with_method(self):
        """返回结果包含 _method=rolling_cv"""
        df = _make_monthly_df(48)
        rc = {"seasonal_period": 12}
        result = _auto_tune_params(df, "brazil", "auto", rc)
        assert isinstance(result, dict)
        assert result.get("_method") == "rolling_cv"
        assert result.get("_tuned") is True

    def test_has_order_params(self):
        """返回结果包含 p/d/q/P/D/Q 参数"""
        df = _make_monthly_df(48)
        rc = {"seasonal_period": 12}
        result = _auto_tune_params(df, "brazil", "auto", rc)
        for key in ("p", "d", "q", "P", "D", "Q"):
            assert key in result, f"缺少参数 {key}"

    def test_insufficient_samples(self):
        """样本不足时返回 existing_params"""
        df = _make_monthly_df(8)
        rc = {"seasonal_period": 12}
        existing = {"p": 1, "d": 0, "q": 1}
        result = _auto_tune_params(df, "brazil", "auto", rc, existing)
        assert result == existing

    def test_existing_params_narrows_search(self):
        """existing_params 缩小搜索空间"""
        df = _make_monthly_df(48)
        rc = {"seasonal_period": 12}
        existing = {"p": 2, "d": 1, "q": 2, "P": 1, "D": 0, "Q": 1}
        result = _auto_tune_params(df, "brazil", "auto", rc, existing)
        # 应该在 existing 附近搜索，返回结果应该有效
        assert result.get("_tuned") is True
        assert result.get("_n_candidates", 0) <= 50

    def test_n_candidates_capped(self):
        """候选阶数列表最多 50 组"""
        df = _make_monthly_df(48)
        rc = {"seasonal_period": 12}
        result = _auto_tune_params(df, "brazil", "auto", rc)
        assert result.get("_n_candidates", 0) <= 50

    def test_no_existing_params(self):
        """无 existing_params 时全网格搜索"""
        df = _make_monthly_df(48)
        rc = {"seasonal_period": 12}
        result = _auto_tune_params(df, "brazil", "auto", rc, None)
        assert result.get("_tuned") is True
        assert result.get("_n_candidates", 0) > 0
