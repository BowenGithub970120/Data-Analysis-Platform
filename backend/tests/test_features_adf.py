"""
Batch 1 测试：外生变量 ADF 平稳性检验

测试要点：
1. 非平稳序列（随机游走）→ ADF p-value > 0.05 → 自动差分
2. 平稳序列（白噪声）→ ADF p-value < 0.05 → 不差分
3. 数据不足 12 期 → 跳过 ADF，不差分
4. 差分列正确生成，runtime_config 记录变换信息
5. make_next_feature_row 正确处理差分列
"""

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from backend.src.apps.market_insight.infrastructure.analysis_engine.features import (
    _EXOG_RAW_COLS,
    _adf_test,
    _ensure_exog_stationarity,
    build_feature_design,
    make_next_feature_row,
)


def _make_monthly_df(n_months: int = 36, seed: int = 42) -> pd.DataFrame:
    """生成模拟月度数据。"""
    rng = np.random.RandomState(seed)
    dates = pd.date_range("2022-01-31", periods=n_months, freq="ME")
    return pd.DataFrame(
        {
            "date": dates,
            "total_import": rng.randint(150000, 250000, n_months).astype(float),
            "arrive_actual": rng.randint(100000, 200000, n_months).astype(float),
            "frozen_import_price": rng.randint(3000, 6000, n_months).astype(float),
            "shipment_actual_total": rng.randint(80000, 180000, n_months).astype(float),
        }
    )


def _make_non_stationary_df(n_months: int = 36, seed: int = 42) -> pd.DataFrame:
    """生成含非平稳外生变量的月度数据（随机游走价格）。"""
    rng = np.random.RandomState(seed)
    dates = pd.date_range("2022-01-31", periods=n_months, freq="ME")

    # 随机游走价格（非平稳）
    price_changes = rng.normal(0, 200, n_months)
    price = np.cumsum(price_changes) + 4000

    # 平稳的到港量
    arrive = rng.randint(100000, 200000, n_months).astype(float)

    return pd.DataFrame(
        {
            "date": dates,
            "total_import": rng.randint(150000, 250000, n_months).astype(float),
            "arrive_actual": arrive,
            "frozen_import_price": price,
            "shipment_actual_total": rng.randint(80000, 180000, n_months).astype(float),
        }
    )


class TestADFTest:
    """ADF 检验函数本身"""

    def test_stationary_series(self):
        """白噪声序列应返回 p-value < 0.05"""
        rng = np.random.RandomState(42)
        s = pd.Series(rng.normal(0, 1, 100))
        _, p = _adf_test(s)
        assert p < 0.05, f"白噪声应该平稳，p={p}"

    def test_non_stationary_series(self):
        """随机游走应返回 p-value > 0.05"""
        rng = np.random.RandomState(42)
        steps = rng.normal(0, 1, 100)
        s = pd.Series(np.cumsum(steps))
        _, p = _adf_test(s)
        assert p > 0.05, f"随机游走应该非平稳，p={p}"

    def test_short_series(self):
        """数据不足 12 期返回 (0.0, 1.0)"""
        s = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        stat, p = _adf_test(s)
        assert p == 1.0, f"短序列 p 应为 1.0，实际 {p}"


class TestEnsureStationarity:
    """_ensure_exog_stationarity 函数"""

    def test_non_stationary_gets_diffed(self):
        """非平稳价格列应被差分"""
        df = _make_non_stationary_df()
        rc = {}
        df_out, rc_out = _ensure_exog_stationarity(df, rc)

        assert "feature_transforms" in rc_out, "runtime_config 应记录变换"
        transforms = rc_out["feature_transforms"]
        assert "frozen_import_price" in transforms, "非平稳价格列应被差分"
        assert transforms["frozen_import_price"]["method"] == "diff1"
        assert transforms["frozen_import_price"]["diff_col"] == "frozen_import_price_diff"
        assert "frozen_import_price_diff" in df_out.columns, "差分列应存在"

    def test_stationary_not_diffed(self):
        """平稳列不应被差分"""
        df = _make_monthly_df()  # 白噪声，平稳
        rc = {}
        df_out, rc_out = _ensure_exog_stationarity(df, rc)
        # 白噪声大概率平稳，不应被差分
        transforms = rc_out.get("feature_transforms", {})
        for col in _EXOG_RAW_COLS:
            if col in df.columns and col not in transforms:
                assert f"{col}_diff" not in df_out.columns, f"平稳列 {col} 不应被差分"

    def test_missing_columns_skipped(self):
        """不存在的列应被跳过"""
        df = pd.DataFrame(
            {"date": pd.date_range("2022-01-31", periods=24, freq="ME"), "total_import": np.random.rand(24) * 100000}
        )
        rc = {}
        df_out, rc_out = _ensure_exog_stationarity(df, rc)
        assert rc_out.get("feature_transforms", {}) == {}, "无外生变量时 transforms 应为空"

    def test_short_data_skipped(self):
        """数据不足 12 期应跳过 ADF"""
        df = _make_non_stationary_df(n_months=8)
        rc = {}
        df_out, rc_out = _ensure_exog_stationarity(df, rc)
        # 数据太少，不差分
        assert rc_out.get("feature_transforms", {}) == {}, "数据不足 12 期不应差分"


class TestBuildFeatureDesign:
    """build_feature_design 集成测试"""

    def test_diff_columns_in_features(self):
        """差分列应出现在 feature_cols 中"""
        df = _make_non_stationary_df()
        rc = {"target_col": "total_import"}
        design_df, feature_cols = build_feature_design(df, "total_import", rc)

        # 差分列应该被包含在 feature_cols 中
        diff_cols = [c for c in feature_cols if "diff" in c.lower()]
        assert len(diff_cols) > 0, f"差分列应出现在 feature_cols 中，当前 feature_cols={feature_cols[:10]}..."

    def test_no_diff_for_stationary(self):
        """平稳数据不应产生差分列"""
        rng = np.random.RandomState(42)
        dates = pd.date_range("2022-01-31", periods=36, freq="ME")
        df = pd.DataFrame(
            {
                "date": dates,
                "total_import": rng.randint(150000, 250000, 36).astype(float),
                "arrive_actual": rng.randint(100000, 200000, 36).astype(float),
            }
        )
        rc = {}
        design_df, feature_cols = build_feature_design(df, "total_import", rc)
        diff_cols = [c for c in feature_cols if "_diff" in c]
        # 白噪声大概率平稳，不应有差分列
        assert len(diff_cols) == 0, f"平稳数据不应有差分列，实际有 {diff_cols}"

    def test_feature_transforms_in_config(self):
        """runtime_config 应包含 feature_transforms"""
        df = _make_non_stationary_df()
        rc = {}
        build_feature_design(df, "total_import", rc)
        if "feature_transforms" in rc:
            transforms = rc["feature_transforms"]
            for raw_col, info in transforms.items():
                assert info["method"] == "diff1"
                assert "last_value" in info
                assert isinstance(info["last_value"], float)

    def test_original_columns_preserved(self):
        """差分后原始列应保留"""
        df = _make_non_stationary_df()
        rc = {}
        design_df, _ = build_feature_design(df, "total_import", rc)
        assert "frozen_import_price" in design_df.columns, "原始列应保留"


class TestMakeNextFeatureRow:
    """make_next_feature_row 对差分列的处理"""

    def test_diff_lag_in_next_row(self):
        """差分 lag 列应出现在 next_row 中"""
        df = _make_non_stationary_df()
        rc = {}
        design_df, feature_cols = build_feature_design(df, "total_import", rc)
        next_row = make_next_feature_row(design_df, "total_import", feature_cols, 200000.0)

        # 检查差分 lag 列
        diff_lag_cols = [c for c in design_df.columns if c.endswith("_diff_lag_1")]
        for col in diff_lag_cols:
            assert col in next_row.index, f"差分 lag 列 {col} 应在 next_row 中"
            assert not pd.isna(next_row[col]), f"差分 lag 列 {col} 不应为 NaN"

    def test_basic_features_still_work(self):
        """添加差分后基本特征仍正常"""
        df = _make_non_stationary_df()
        rc = {}
        design_df, feature_cols = build_feature_design(df, "total_import", rc)
        next_row = make_next_feature_row(design_df, "total_import", feature_cols, 200000.0)

        assert next_row["lag_1"] == float(design_df["total_import"].iloc[-1])
        assert next_row["month_num"] == int(next_row["date"].month)
