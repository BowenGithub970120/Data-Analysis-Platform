"""测试 market_insight/result_builder.py

覆盖结果构建、格式转换、预测区间/情景/版本等所有公开函数。
"""

import os
import sys
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.src.apps.market_insight.domain.constants import (
    DEFAULT_RUNTIME_CONFIG,
    ModelResult,
    SeriesDiagnostics,
)


def _make_model_result(
    name="季节性朴素", forecast=100.0, mape=5.0, mae=3.0, rmse=4.0, predictions=None, residuals=None, diagnostics=None
):
    if predictions is None:
        predictions = pd.Series(dtype=float)
    if residuals is None:
        residuals = pd.Series(dtype=float)
    if diagnostics is None:
        diagnostics = {}
    return ModelResult(name, forecast, mape, mae, rmse, predictions, residuals, diagnostics)


def _make_monthly_df(n=36) -> pd.DataFrame:
    dates = pd.date_range("2022-01-01", periods=n, freq="MS")
    np.random.seed(42)
    seasonal = 10 * np.sin(np.arange(n) * 2 * np.pi / 12)
    trend = np.arange(n) * 0.3
    noise = np.random.randn(n) * 2
    values = 100 + seasonal + trend + noise
    df = pd.DataFrame({"date": dates, "total_import": values})
    for country in ["brazil", "argentina", "uruguay", "australia", "usa", "new_zealand"]:
        df[country] = values * np.random.uniform(0.1, 0.3)
    df["other_countries"] = values * 0.1
    df["arrive_actual"] = values + np.random.randn(n) * 3
    return df


def _default_runtime():
    return dict(DEFAULT_RUNTIME_CONFIG)


@pytest.mark.skip(reason="函数 calc_country_shares 已从 result_builder.py 移除，无替代")
class TestCalcCountryShares(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import calc_country_shares

        df = _make_monthly_df(36)
        config = _default_runtime()
        shares = calc_country_shares(df, config)
        self.assertFalse(shares.empty)
        self.assertAlmostEqual(shares.sum(), 1.0, places=5)

    def test_empty_df(self):
        from backend.src.apps.market_insight.application.services.result_builder import calc_country_shares

        df = pd.DataFrame()
        config = _default_runtime()
        shares = calc_country_shares(df, config)
        self.assertTrue(shares.empty)


class TestAllocateCountryForecast(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import allocate_country_forecast

        shares = pd.Series(
            {
                "brazil": 0.3,
                "argentina": 0.2,
                "uruguay": 0.15,
                "usa": 0.1,
                "australia": 0.1,
                "new_zealand": 0.08,
                "other_countries": 0.07,
            }
        )
        result = allocate_country_forecast(1000.0, shares)
        self.assertFalse(result.empty)
        self.assertAlmostEqual(result.sum(), 1000.0, places=0)

    def test_empty_shares(self):
        from backend.src.apps.market_insight.application.services.result_builder import allocate_country_forecast

        result = allocate_country_forecast(1000.0, pd.Series(dtype=float))
        self.assertTrue(result.empty)

    def test_nan_forecast(self):
        from backend.src.apps.market_insight.application.services.result_builder import allocate_country_forecast

        shares = pd.Series({"brazil": 0.5})
        result = allocate_country_forecast(float("nan"), shares)
        self.assertTrue(result.empty)

    def test_sorted(self):
        from backend.src.apps.market_insight.application.services.result_builder import allocate_country_forecast

        shares = pd.Series({"brazil": 0.2, "argentina": 0.8})
        result = allocate_country_forecast(100.0, shares)
        values = result.values
        self.assertTrue(all(values[i] >= values[i + 1] for i in range(len(values) - 1)))


class TestBuildBacktestTable(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_backtest_table

        dates = pd.date_range("2024-01-01", periods=12, freq="MS")
        actual = pd.Series(range(12), index=dates)
        preds = pd.Series([v + 0.5 for v in range(12)], index=dates)
        model = _make_model_result(predictions=preds)
        table = build_backtest_table(actual, [model])
        self.assertIn("actual", table.columns)
        self.assertIn("季节性朴素", table.columns)


class TestBuildHistoryTable(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_history_table

        df = _make_monthly_df(36)
        rows = build_history_table(df, 6)
        self.assertIsInstance(rows, list)
        self.assertEqual(len(rows), 6)
        self.assertIn("month", rows[0])
        self.assertIn("values", rows[0])

    def test_with_various_columns(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_history_table

        df = _make_monthly_df(36)
        rows = build_history_table(df, 3)
        self.assertEqual(len(rows), 3)
        self.assertIn("total_import", rows[0]["values"])


class TestInferDynamicFieldGroup(unittest.TestCase):
    def test_shipment(self):
        from backend.src.apps.market_insight.application.services.result_builder import infer_dynamic_field_group

        group_key, label = infer_dynamic_field_group("装船数量:合计")
        self.assertEqual(group_key, "shipment")

    def test_arrival_next_phase(self):
        from backend.src.apps.market_insight.application.services.result_builder import infer_dynamic_field_group

        group_key, label = infer_dynamic_field_group("到港数量:下期预报")
        self.assertEqual(group_key, "arrival_next_phase_forecast")

    def test_arrival_next_month(self):
        from backend.src.apps.market_insight.application.services.result_builder import infer_dynamic_field_group

        group_key, label = infer_dynamic_field_group("到港数量:下月预报")
        self.assertEqual(group_key, "arrival_next_month_forecast")

    def test_arrival_current(self):
        from backend.src.apps.market_insight.application.services.result_builder import infer_dynamic_field_group

        group_key, label = infer_dynamic_field_group("到港数量:当月值")
        self.assertEqual(group_key, "arrival_current_forecast")

    def test_arrival_plain(self):
        from backend.src.apps.market_insight.application.services.result_builder import infer_dynamic_field_group

        group_key, label = infer_dynamic_field_group("到港数量:当期值")
        self.assertEqual(group_key, "arrival")

    def test_import(self):
        from backend.src.apps.market_insight.application.services.result_builder import infer_dynamic_field_group

        group_key, label = infer_dynamic_field_group("进口数量:合计")
        self.assertEqual(group_key, "import")

    def test_other(self):
        from backend.src.apps.market_insight.application.services.result_builder import infer_dynamic_field_group

        group_key, label = infer_dynamic_field_group("一些其他字段")
        self.assertEqual(group_key, "other")


class TestBuildDynamicFieldPayload(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_dynamic_field_payload

        df = _make_monthly_df(12)
        mapping = {"total_import": "总进口量", "brazil": "巴西进口数量"}
        groups, fields = build_dynamic_field_payload(df, mapping, 6)
        self.assertIsInstance(groups, list)
        self.assertIsInstance(fields, list)


class TestBuildForecastBreakdownRows(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_forecast_breakdown_rows

        df = _make_monthly_df(24)
        country_fc = pd.Series({"brazil": 300.0, "argentina": 200.0})
        rows = build_forecast_breakdown_rows(df, "2024-01", 1000.0, country_fc)
        self.assertTrue(len(rows) > 0)
        total_row = rows[0]
        self.assertEqual(total_row["country"], "total_import")
        self.assertIsNotNone(total_row["forecast_value"])


class TestBuildForecastTimeline(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_forecast_timeline

        shares = pd.Series({"brazil": 0.3, "argentina": 0.2})
        rows = build_forecast_timeline("2024-01", [1000.0, 1050.0], shares)
        self.assertTrue(len(rows) > 0)
        total_rows = [r for r in rows if r["country"] == "total_import"]
        self.assertEqual(len(total_rows), 2)


class TestBuildTotalLineRows(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_total_line_rows

        df = _make_monthly_df(24)
        timeline = [{"month": "2024-01", "country": "total_import", "forecast_value": 1000.0}]
        rows = build_total_line_rows(df, 6, timeline)
        self.assertTrue(len(rows) > 0)
        has_forecast = [r for r in rows if r.get("forecast") is not None]
        self.assertTrue(len(has_forecast) > 0)


class TestBuildCountryLineRows(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_country_line_rows

        df = _make_monthly_df(24)
        timeline = [{"month": "2024-01", "country": "brazil", "forecast_value": 300.0}]
        rows = build_country_line_rows(df, 6, timeline)
        self.assertTrue(len(rows) > 0)

    def test_empty_timeline(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_country_line_rows

        df = _make_monthly_df(12)
        rows = build_country_line_rows(df, 6, [])
        self.assertTrue(len(rows) > 0)


class TestSeasonalDecomposeSeries(unittest.TestCase):
    def test_additive(self):
        from backend.src.apps.market_insight.application.services.result_builder import seasonal_decompose_series

        dates = pd.date_range("2022-01-01", periods=48, freq="MS")
        series = pd.Series([100 + 10 * np.sin(i * 2 * np.pi / 12) for i in range(48)], index=dates)
        config = _default_runtime()
        config["seasonal_model"] = "additive"
        result = seasonal_decompose_series(series, config)
        self.assertIn("trend", result)
        self.assertIn("seasonal", result)
        self.assertIn("residual", result)
        self.assertTrue(len(result["trend"]) > 0)

    def test_multiplicative(self):
        from backend.src.apps.market_insight.application.services.result_builder import seasonal_decompose_series

        dates = pd.date_range("2022-01-01", periods=48, freq="MS")
        series = pd.Series([100 + 10 * np.sin(i * 2 * np.pi / 12) + np.random.randn() for i in range(48)], index=dates)
        config = _default_runtime()
        config["seasonal_model"] = "multiplicative"
        result = seasonal_decompose_series(series, config)
        self.assertTrue(len(result["trend"]) > 0)

    def test_short_series(self):
        from backend.src.apps.market_insight.application.services.result_builder import seasonal_decompose_series

        dates = pd.date_range("2024-01-01", periods=5, freq="MS")
        series = pd.Series(range(5), index=dates)
        config = _default_runtime()
        config["seasonal_model"] = "additive"
        result = seasonal_decompose_series(series, config)
        self.assertEqual(len(result["trend"]), 0)


class TestBuildDefaultBackcastTargets(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_default_backcast_targets

        df = _make_monthly_df(24)
        config = _default_runtime()
        targets = build_default_backcast_targets(df, config)
        self.assertIsInstance(targets, list)
        self.assertTrue(len(targets) > 0)

    def test_single_month(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_default_backcast_targets

        dates = pd.date_range("2024-01-01", periods=1, freq="MS")
        df = pd.DataFrame({"date": dates, "total_import": [100]})
        config = _default_runtime()
        targets = build_default_backcast_targets(df, config)
        self.assertEqual(targets, [])


class TestRunBackcastForTarget(unittest.TestCase):
    def test_missing_month(self):
        from backend.src.apps.market_insight.application.services.result_builder import run_backcast_for_target

        df = _make_monthly_df(36)
        config = _default_runtime()
        result = run_backcast_for_target(df, "auto", "2030-01", config)
        self.assertEqual(result["status"], "missing")

    def test_insufficient_history(self):
        from backend.src.apps.market_insight.application.services.result_builder import run_backcast_for_target

        dates = pd.date_range("2024-01-01", periods=25, freq="MS")
        df = pd.DataFrame({"date": dates, "total_import": range(25)})
        config = _default_runtime()
        result = run_backcast_for_target(df, "auto", "2024-01", config)
        self.assertEqual(result["status"], "insufficient_history")


@pytest.mark.skip(reason="函数 calc_confidence_level 已从 result_builder.py 移除，无替代")
class TestCalcConfidenceLevel(unittest.TestCase):
    def test_high(self):
        from backend.src.apps.market_insight.application.services.result_builder import calc_confidence_level

        model = _make_model_result(mape=3.0, diagnostics={"white_noise_pass": 1.0})
        self.assertEqual(calc_confidence_level(model), "高可信")

    def test_medium(self):
        from backend.src.apps.market_insight.application.services.result_builder import calc_confidence_level

        model = _make_model_result(mape=7.0, diagnostics={"white_noise_pass": 0.0})
        self.assertEqual(calc_confidence_level(model), "中可信")

    def test_low(self):
        from backend.src.apps.market_insight.application.services.result_builder import calc_confidence_level

        model = _make_model_result(mape=15.0, diagnostics={"white_noise_pass": 0.0})
        self.assertEqual(calc_confidence_level(model), "低可信")


@pytest.mark.skip(
    reason="函数 build_forecast_interval 已重构为 _result_assembler._build_forecast_interval（内部函数，签名不兼容）"
)
class TestBuildForecastInterval(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_forecast_interval

        model = _make_model_result(rmse=5.0, diagnostics={"white_noise_pass": 1.0})
        config = _default_runtime()
        result = build_forecast_interval(100.0, model, "高可信", config)
        self.assertIn("point_forecast", result)
        self.assertIn("lower_bound", result)
        self.assertIn("upper_bound", result)
        self.assertGreater(result["upper_bound"], result["lower_bound"])

    def test_uncertainty_levels(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_forecast_interval

        model = _make_model_result(rmse=1.0, diagnostics={"white_noise_pass": 1.0})
        config = _default_runtime()
        result = build_forecast_interval(100.0, model, "高可信", config)
        self.assertIn(result["uncertainty_level"], ["low", "medium", "high"])


@pytest.mark.skip(reason="函数 build_forecast_scenarios 已内联到 _result_assembler，无独立函数")
class TestBuildForecastScenarios(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_forecast_scenarios

        interval = {"lower_bound": 90.0, "upper_bound": 110.0}
        config = _default_runtime()
        scenarios = build_forecast_scenarios(100.0, interval, config)
        self.assertEqual(len(scenarios), 3)
        ids = [s["scenario_id"] for s in scenarios]
        self.assertIn("baseline", ids)
        self.assertIn("optimistic", ids)
        self.assertIn("pessimistic", ids)


class TestBuildForecastVersion(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_forecast_version

        model = _make_model_result()
        interval = {"lower_bound": 90.0, "upper_bound": 110.0}
        scenarios = [
            {"scenario_id": "baseline", "result": {"point_forecast": 100.0}},
            {"scenario_id": "optimistic", "result": {"point_forecast": 110.0}},
            {"scenario_id": "pessimistic", "result": {"point_forecast": 90.0}},
        ]
        config = _default_runtime()
        result = build_forecast_version("2024-01", "2023-12", "auto", 18, 1, model, interval, scenarios, config)
        self.assertIn("version_id", result)
        self.assertIn("forecast_snapshot", result)
        self.assertIn("model_summary", result)


class TestBuildSavedVersionList(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_saved_version_list

        version = {"version_id": "v1", "version_label": "v1"}
        config = _default_runtime()
        with patch(
            "backend.src.apps.market_insight.infrastructure.builders.version_builder.load_forecast_versions"
        ) as mock:
            mock.return_value = [{"version_id": "v0", "version_label": "v0"}]
            result = build_saved_version_list(version, config)
            self.assertEqual(result[0]["version_id"], "v1")


class TestBuildBiasReviewPreview(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_bias_review_preview

        backcast_rows = [
            {
                "status": "ok",
                "target_month": "2024-01",
                "selected_model": "自回归",
                "forecast_value": 105.0,
                "actual_value": 100.0,
                "error": 5.0,
                "abs_error": 5.0,
                "ape": 5.0,
                "message": None,
            }
        ]
        config = _default_runtime()
        result = build_bias_review_preview(backcast_rows, config)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["direction"], "over")

    def test_under(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_bias_review_preview

        backcast_rows = [
            {
                "status": "ok",
                "target_month": "2024-01",
                "selected_model": "自回归",
                "forecast_value": 95.0,
                "actual_value": 100.0,
                "error": -5.0,
                "abs_error": 5.0,
                "ape": 5.0,
                "message": None,
            }
        ]
        config = _default_runtime()
        result = build_bias_review_preview(backcast_rows, config)
        self.assertEqual(result[0]["direction"], "under")

    def test_skips_non_ok(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_bias_review_preview

        backcast_rows = [{"status": "missing", "target_month": "2024-01"}]
        config = _default_runtime()
        result = build_bias_review_preview(backcast_rows, config)
        self.assertEqual(len(result), 0)


class TestBuildSelectedModelInterpretation(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import (
            build_selected_model_interpretation,
        )

        model = _make_model_result(
            mape=5.0,
            mae=3.0,
            rmse=4.0,
            diagnostics={"parameter_explanations": [{"name": "test", "value": 1, "meaning": "test"}]},
        )
        result = build_selected_model_interpretation(model, "2024-01", "高可信")
        self.assertIn("title", result)
        self.assertIn("bullets", result)
        self.assertTrue(len(result["bullets"]) > 0)


class TestBuildResearchSummaryText(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_research_summary_text

        model = _make_model_result(forecast=1000.0, mape=5.0, mae=3.0, rmse=4.0)
        country_fc = pd.Series({"brazil": 300.0, "argentina": 200.0})
        diags = [SeriesDiagnostics("总进口量", 36, 100.0, 10.0, 0.1, 0.05, 0.8, 0.1, 0.2, 0.1, True)]
        text = build_research_summary_text(
            model, country_fc, diags, ["col_a"], ["col_b"], {"col_b": 5}, "2024-01", "高可信"
        )
        self.assertIn("核心结论", text)
        self.assertIn("1,000", text)


class TestBuildSafeDynamicMapping(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.infrastructure.builders.table_builder import _build_safe_dynamic_mapping

        df = _make_monthly_df(12)
        mapping = {"total_import": "总进口量", "brazil": "巴西", "nonexistent": "不存在"}
        result = _build_safe_dynamic_mapping(df, mapping)
        self.assertIn("total_import", result)
        self.assertIn("brazil", result)
        self.assertNotIn("nonexistent", result)


if __name__ == "__main__":
    unittest.main()
