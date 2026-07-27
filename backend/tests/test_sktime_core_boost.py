"""
Comprehensive tests for low-coverage sktime service modules.
Covers: export, template, catalog, data, analyze, diagnostics, forecast, result, backtest.
All external dependencies mocked via unittest.mock.
"""

import csv
import io
import unittest
from unittest.mock import MagicMock, patch

# ── Fixtures ───────────────────────────────────────────────────────────────────


def _make_result(**overrides):
    """Build a minimal task result dict."""
    base = {
        "task_id": "t-001",
        "dataset_name": "sales",
        "series_name": "revenue",
        "recommended_model_label": "ARIMA(1,0,1)",
        "recommendation_reason": "Best MAPE.",
        "leaderboard": [
            {
                "rank": 1,
                "model_key": "arima",
                "model_label": "ARIMA(1,0,1)",
                "category": "classical",
                "metrics": {"mae": 2.5, "rmse": 3.1, "mape": 4.2},
                "notes": ["good"],
            },
            {
                "rank": 2,
                "model_key": "ets",
                "model_label": "ETS(A,A,M)",
                "category": "exponential_smoothing",
                "metrics": {"mae": 3.0, "rmse": 4.0, "mape": 5.8},
                "notes": ["ok"],
            },
        ],
        "prediction": {
            "prediction_points": [
                {"timestamp": "2026-01", "value": 100.0},
                {"timestamp": "2026-02", "value": 102.0},
            ],
            "confidence_interval": [
                {"timestamp": "2026-01", "lower": 95.0, "upper": 105.0},
                {"timestamp": "2026-02", "lower": 97.0, "upper": 107.0},
            ],
        },
        "diagnostics": {
            "status": "healthy",
            "summary": "Residuals look OK.",
            "ljung_box_pvalue": 0.35,
            "residual_mean": 0.02,
            "residual_std": 1.15,
            "warnings": ["small sample"],
            "residual_points": [{"timestamp": "2025-06", "value": 0.1}],
            "acf": [{"lag": 1, "value": 0.12}],
            "pacf": [{"lag": 1, "value": 0.08}],
        },
        "decision_cards": {
            "headline": "Revenue forecast stable",
            "conclusion_points": ["MAPE under 5%"],
            "risks": ["seasonality shift"],
            "next_actions": ["monitor Q1"],
        },
    }
    base.update(overrides)
    return base


def _make_prediction_row(**overrides):
    """Build a minimal prediction row dict."""
    base = {
        "id": "p-001",
        "model_id": "m-001",
        "dataset_name": "sales",
        "series_name": "revenue",
        "horizon": 6,
        "prediction_points": [
            {"timestamp": "2026-01", "value": 100.0},
            {"timestamp": "2026-02", "value": 102.0},
        ],
        "confidence_interval": [
            {"timestamp": "2026-01", "lower": 95.0, "upper": 105.0},
            {"timestamp": "2026-02", "lower": 97.0, "upper": 107.0},
        ],
        "summary": {
            "last_observation": 98.0,
            "mean_forecast": 101.0,
            "max_forecast": 102.0,
            "min_forecast": 100.0,
            "model_label": "ARIMA",
        },
        "created_at": "2026-05-23T10:00:00",
    }
    base.update(overrides)
    return base


def _make_train_result(**overrides):
    """Build a minimal train_result dict."""
    base = {
        "model_id": "m-001",
        "model_name": "arima",
        "model_label": "ARIMA(1,0,1)",
        "forecast_horizon": 6,
        "metrics": {"mae": 2.5, "rmse": 3.1, "mape": 4.2, "aic": 120.0},
        "fitted_points": [
            {"timestamp": "2025-01", "value": 90.0},
            {"timestamp": "2025-02", "value": 92.0},
            {"timestamp": "2025-03", "value": 91.5},
        ],
        "train_summary": {"sample_size": 36, "start": "2023-01", "end": "2025-12"},
        "normalized_params": {"order": (1, 0, 1)},
    }
    base.update(overrides)
    return base


# ══════════════════════════════════════════════════════════════════════════════
# 1. Export Service Tests
# ══════════════════════════════════════════════════════════════════════════════


class TestSktimeExportService(unittest.TestCase):
    def setUp(self):
        self.mock_result_service = MagicMock()
        from backend.src.apps.market_data.infrastructure.market_sktime.export import SktimeExportService

        self.service = SktimeExportService(result_service=self.mock_result_service)

    # -- export_result_artifact --

    def test_export_package(self):
        self.mock_result_service.get_result.return_value = _make_result()
        with patch.object(self.service, "_build_excel_export") as mock_excel:
            mock_excel.return_value = {"filename": "pkg.xlsx", "content": b"data"}
            result = self.service.export_result_artifact("r-001", "package")
        self.assertEqual(result["filename"], "pkg.xlsx")

    def test_export_leaderboard(self):
        self.mock_result_service.get_result.return_value = _make_result()
        result = self.service.export_result_artifact("r-001", "leaderboard")
        self.assertIn("leaderboard.csv", result["filename"])
        self.assertEqual(result["content_type"], "text/csv; charset=utf-8")

    def test_export_predictions(self):
        self.mock_result_service.get_result.return_value = _make_result()
        result = self.service.export_result_artifact("r-001", "predictions")
        self.assertIn("predictions.csv", result["filename"])

    def test_export_diagnostics(self):
        self.mock_result_service.get_result.return_value = _make_result()
        result = self.service.export_result_artifact("r-001", "diagnostics")
        self.assertIn("diagnostics.csv", result["filename"])

    def test_export_decision(self):
        self.mock_result_service.get_result.return_value = _make_result()
        result = self.service.export_result_artifact("r-001", "decision")
        self.assertIn("decision.csv", result["filename"])

    def test_export_unknown_type_raises(self):
        self.mock_result_service.get_result.return_value = _make_result()
        with self.assertRaises(ValueError, msg="不支持的导出类型"):
            self.service.export_result_artifact("r-001", "unknown_type")

    def test_export_empty_leaderboard_raises(self):
        self.mock_result_service.get_result.return_value = _make_result(leaderboard=[])
        with self.assertRaises(ValueError, msg="当前结果暂无排行榜可导出"):
            self.service.export_result_artifact("r-001", "leaderboard")

    def test_export_empty_predictions_raises(self):
        r = _make_result(prediction={"prediction_points": [], "confidence_interval": []})
        self.mock_result_service.get_result.return_value = r
        with self.assertRaises(ValueError, msg="当前结果暂无预测点位可导出"):
            self.service.export_result_artifact("r-001", "predictions")

    def test_export_no_diagnostics_raises(self):
        r = _make_result(diagnostics=None)
        self.mock_result_service.get_result.return_value = r
        with self.assertRaises(ValueError, msg="当前结果暂无诊断摘要可导出"):
            self.service.export_result_artifact("r-001", "diagnostics")

    def test_export_no_decision_raises(self):
        r = _make_result(decision_cards=None)
        self.mock_result_service.get_result.return_value = r
        with self.assertRaises(ValueError, msg="当前结果暂无自动结论可导出"):
            self.service.export_result_artifact("r-001", "decision")

    # -- artifact key normalization --

    def test_artifact_key_normalized_to_lower(self):
        self.mock_result_service.get_result.return_value = _make_result()
        result = self.service.export_result_artifact("r-001", "LEADERBOARD")
        self.assertIn("leaderboard.csv", result["filename"])

    def test_artifact_key_stripped_and_lowered(self):
        self.mock_result_service.get_result.return_value = _make_result()
        result = self.service.export_result_artifact("r-001", "  Predictions  ")
        self.assertIn("predictions.csv", result["filename"])

    def test_none_artifact_key_handled(self):
        self.mock_result_service.get_result.return_value = _make_result()
        with self.assertRaises(ValueError):
            self.service.export_result_artifact("r-001", None)

    # -- _build_csv_export --

    def test_build_csv_export_basic(self):
        rows = [{"a": 1, "b": 2}, {"a": 3, "b": 4}]
        result = self.service._build_csv_export("test.csv", rows)
        self.assertEqual(result["filename"], "test.csv")
        decoded = result["content"].decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(decoded))
        data = list(reader)
        self.assertEqual(len(data), 2)

    def test_build_csv_empty_rows(self):
        result = self.service._build_csv_export("empty.csv", [])
        # Empty CSV still writes UTF-8 BOM header \xef\xbb\xbf
        content = result["content"]
        self.assertTrue(content.startswith(b"\xef\xbb\xbf") or content == b"")

    # -- _build_multisection_csv_export --

    def test_multisection_csv(self):
        sections = [("sec1", [{"k": "v"}]), ("sec2", [])]
        result = self.service._build_multisection_csv_export("multi.csv", sections)
        content = result["content"].decode("utf-8-sig")
        self.assertIn("# sec1", content)

    # -- _slugify --

    def test_slugify_normal(self):
        self.assertEqual(self.service._slugify("Sales Revenue"), "sales_revenue")

    def test_slugify_special_chars(self):
        self.assertEqual(self.service._slugify("Hello! World@#"), "hello_world")

    def test_slugify_double_underscore(self):
        self.assertEqual(self.service._slugify("a  b"), "a_b")

    def test_slugify_none(self):
        self.assertEqual(self.service._slugify(None), "export")

    def test_slugify_empty(self):
        self.assertEqual(self.service._slugify(""), "export")

    # -- _normalize_sheet_rows --

    def test_normalize_sheet_rows_with_list_values(self):
        rows = [{"a": [1, 2]}]
        df = self.service._normalize_sheet_rows(rows)
        self.assertEqual(df.iloc[0]["a"], "[1, 2]")

    def test_normalize_sheet_rows_empty(self):
        df = self.service._normalize_sheet_rows([])
        self.assertIn("empty", df.columns)


# ══════════════════════════════════════════════════════════════════════════════
# 2. Template Service Tests
# ══════════════════════════════════════════════════════════════════════════════


class TestSktimeTemplateService(unittest.TestCase):
    """
    Template service imports `store` at module level from registry.
    Key fix: @patch on setUp does NOT persist to test methods.
    Must apply @patch decorators directly on each test method, or use a helper
    that creates the service inside the patched context.
    """

    def _make_template_svc(self, mock_store):
        """Helper to create SktimeTemplateService within an active store patch."""
        mock_store.list_templates.return_value = []
        mock_store.list_impulse_scenarios.return_value = []
        from backend.src.apps.market_data.infrastructure.market_sktime.template import SktimeTemplateService

        return SktimeTemplateService()

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.template.store")
    def test_list_templates_no_context(self, mock_store):
        svc = self._make_template_svc(mock_store)
        svc.list_templates(None)
        mock_store.list_templates.assert_called_once()

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.template.store")
    def test_list_templates_with_context_filters_public(self, mock_store):
        svc = self._make_template_svc(mock_store)
        tmpl = {"id": "t1", "visibility": "public", "user_id": "u1", "tenant_id": None}
        private = {"id": "t2", "visibility": "private", "user_id": "u2", "tenant_id": None}
        mock_store.list_templates.return_value = [tmpl, private]
        result = svc.list_templates({"user_id": "u3"})
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["id"], "t1")

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.template.store")
    def test_list_templates_own_private_visible(self, mock_store):
        svc = self._make_template_svc(mock_store)
        tmpl = {"id": "t1", "visibility": "private", "user_id": "u1", "tenant_id": "t1"}
        mock_store.list_templates.return_value = [tmpl]
        result = svc.list_templates({"user_id": "u1"})
        self.assertEqual(len(result), 1)

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.template.store")
    def test_list_impulse_scenarios_no_context(self, mock_store):
        svc = self._make_template_svc(mock_store)
        svc.list_impulse_scenarios(None)
        mock_store.list_impulse_scenarios.assert_called_once()

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.template.store")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.template.sktime_registry")
    def test_save_impulse_scenario_returns_payload(self, mock_reg, mock_store):
        svc = self._make_template_svc(mock_store)
        payload = svc.save_impulse_scenario(name="test scenario", model_key="arima", visibility="public", params={})
        self.assertIn("id", payload)
        self.assertEqual(payload["name"], "test scenario")
        mock_store.put_impulse_scenario.assert_called_once()

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.template.store")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.template.sktime_registry")
    def test_save_template_returns_payload(self, mock_reg, mock_store):
        svc = self._make_template_svc(mock_store)
        payload = svc.save_template(name="my tpl", model_key="arima", params={"order": (1, 0, 1)})
        self.assertIn("id", payload)
        self.assertEqual(payload["name"], "my tpl")
        mock_store.put_template.assert_called_once()


# ══════════════════════════════════════════════════════════════════════════════
# 3. Catalog Service Tests
# ══════════════════════════════════════════════════════════════════════════════


class TestSktimeCatalogService(unittest.TestCase):
    """
    Catalog service imports sktime_registry at module level and calls
    autodiscover() in __init__. @patch on setUp doesn't persist to test methods,
    so we create the service inside each test's patched context.
    """

    def _make_catalog_svc(self, mock_reg):
        """Create catalog service with pre-configured mock registry."""
        fake_model = MagicMock()
        fake_model.key = "arima"
        fake_model.label = "ARIMA"
        fake_model.description = "AutoRegressive"
        fake_model.category = "classical"
        fake_model.supports_auto_tune = True
        fake_model.supports_exogenous = False
        fake_model.recommended_for = ["univariate"]
        fake_model.quick_start_params = {"order": (1, 0, 1)}
        fake_model.model_cls.scenario_tags = ["trend"]
        fake_model.model_cls.preferred_sample_range = {"min": 24}

        mock_reg.list_models.return_value = [fake_model]
        mock_reg.autodiscover.return_value = None
        mock_reg.get_schema.return_value = {"type": "object"}

        from backend.src.apps.market_data.infrastructure.market_sktime.catalog import SktimeCatalogService

        return SktimeCatalogService()

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.catalog.ParamSchemaParser")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.catalog.sktime_registry")
    def test_get_model_catalog_returns_list(self, reg, pp_cls):
        pp_instance = MagicMock()
        pp_instance.build_defaults.return_value = {"order": (1, 0, 1)}
        pp_cls.return_value = pp_instance

        svc = self._make_catalog_svc(reg)
        catalog = svc.get_model_catalog()
        self.assertIsInstance(catalog, list)
        self.assertEqual(len(catalog), 1)
        self.assertEqual(catalog[0]["key"], "arima")

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.catalog.ParamSchemaParser")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.catalog.sktime_registry")
    def test_get_model_list_alias(self, reg, pp_cls):
        pp_instance = MagicMock()
        pp_instance.build_defaults.return_value = {"order": (1, 0, 1)}
        pp_cls.return_value = pp_instance

        svc = self._make_catalog_svc(reg)
        self.assertEqual(svc.get_model_catalog(), svc.get_model_list())

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.catalog.ParamSchemaParser")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.catalog.sktime_registry")
    def test_get_model_schema(self, reg, pp_cls):
        pp_instance = MagicMock()
        pp_instance.build_defaults.return_value = {"order": (1, 0, 1)}
        pp_cls.return_value = pp_instance

        svc = self._make_catalog_svc(reg)
        schema = svc.get_model_schema("arima")
        self.assertEqual(schema["model_key"], "arima")
        self.assertIn("schema", schema)
        self.assertIn("defaults", schema)

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.catalog.ParamSchemaParser")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.catalog.sktime_registry")
    def test_get_health_status(self, reg, pp_cls):
        pp_instance = MagicMock()
        pp_instance.build_defaults.return_value = {"order": (1, 0, 1)}
        pp_cls.return_value = pp_instance

        svc = self._make_catalog_svc(reg)
        health = svc.get_health_status()
        self.assertEqual(health["status"], "ok")
        self.assertEqual(health["model_count"], 1)


# ══════════════════════════════════════════════════════════════════════════════
# 4. Data Service Tests
# ══════════════════════════════════════════════════════════════════════════════


class TestSktimeDataService(unittest.TestCase):
    """
    Data service imports functions at module level FROM market_data_adapter:
      from backend.src.apps.market_data.infrastructure.market_data_adapter import get_market_series, ...
    These become local names in data.py's namespace. We must patch at
    backend.src.apps.market_data.infrastructure.market_sktime.data.<func_name> (where they are LOOKED UP),
    NOT at the source module path.
    """

    def setUp(self):
        from backend.src.apps.market_data.infrastructure.market_sktime.data import SktimeDataService

        self.SktimeDataService = SktimeDataService

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.data.test_project_source")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.data.preview_project_series")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.data.get_project_series")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.data.get_market_series")
    def test_get_market_data_delegates(self, gm, gp, gpp, gts):
        gm.return_value = {}
        svc = self.SktimeDataService()
        svc.get_market_data("source", "SYM", "2025-01", "2025-12", "M")
        gm.assert_called_once_with("source", "SYM", "2025-01", "2025-12", "M")

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.data.test_project_source")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.data.preview_project_series")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.data.get_project_series")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.data.get_market_series")
    def test_get_project_series_delegates(self, gm, gp, gpp, gts):
        gp.return_value = {}
        svc = self.SktimeDataService()
        svc.get_project_series("sk", "close", None, None, None, None, "D")
        gp.assert_called_once_with("sk", "close", None, None, None, None, "D")

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.data.test_project_source")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.data.preview_project_series")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.data.get_project_series")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.data.get_market_series")
    def test_preview_project_series_delegates(self, gm, gp, gpp, gts):
        gpp.return_value = {}
        svc = self.SktimeDataService()
        svc.preview_project_series("sk", "close", None, None, None, None, "D")
        gpp.assert_called_once()

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.data.test_project_source")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.data.preview_project_series")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.data.get_project_series")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.data.get_market_series")
    def test_test_project_source_delegates(self, gm, gp, gpp, gts):
        gts.return_value = {}
        svc = self.SktimeDataService()
        svc.test_project_source("sk", "AAPL")
        gts.assert_called_once_with("sk", "AAPL")


# ══════════════════════════════════════════════════════════════════════════════
# 5. Analyze Service Tests
# ══════════════════════════════════════════════════════════════════════════════


class TestSktimeAnalyzeService(unittest.TestCase):
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.analyze.TASK_EXECUTOR")
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.analyze.TASK_REGISTRY", {})
    def setUp(self, executor_mock):
        executor_mock.submit = MagicMock(return_value=MagicMock())
        from backend.src.apps.market_data.infrastructure.market_sktime.analyze import SktimeAnalyzeService

        self.SktimeAnalyzeService = SktimeAnalyzeService
        self.service = SktimeAnalyzeService(forecast_service=None, audit_service=None, utils_service=None)

    def test_submit_creates_task_entry(self):
        ctx = {"user_id": "u1", "tenant_id": "t1"}
        with patch("backend.src.apps.market_data.infrastructure.market_sktime.analyze.TASK_REGISTRY", {}) as reg:
            result = self.service.submit_analyze_task(
                dataset_name="ds",
                series_name="sr",
                timestamps=["2025-01"],
                values=[100.0],
                model_key="arima",
                frequency="M",
                forecast_horizon=6,
                params=None,
                exogenous=None,
                backtest_config=None,
                benchmark_model_keys=None,
                model_keys=None,
                seasonality_detected=None,
                request_context=ctx,
            )
            self.assertIn("task_id", result)
            self.assertEqual(result["status"], "pending")
            self.assertIn(result["task_id"], reg)

    def test_set_task_state_updates_existing(self):
        fake_task = {"task_id": "tk1", "status": "running", "progress": 50, "result": None, "error": None}
        with patch(
            "backend.src.apps.market_data.infrastructure.market_sktime.analyze.TASK_REGISTRY", {"tk1": dict(fake_task)}
        ):
            self.service._set_task_state("tk1", status="success", progress=100, result={"ok": True})
            from backend.src.apps.market_data.infrastructure.market_sktime.analyze import TASK_REGISTRY

            self.assertEqual(TASK_REGISTRY["tk1"]["status"], "success")
            self.assertEqual(TASK_REGISTRY["tk1"]["progress"], 100)

    def test_set_task_state_missing_key_no_error(self):
        with patch("backend.src.apps.market_data.infrastructure.market_sktime.analyze.TASK_REGISTRY", {}):
            self.service._set_task_state("nonexistent", status="failed", progress=100)

    def test_preprocess_series_raises_without_utils(self):
        service = self.SktimeAnalyzeService(utils_service=None)
        with self.assertRaises(RuntimeError):
            service.preprocess_series(
                "ds",
                "sr",
                ["2025-01"],
                [100.0],
                "M",
                "interpolate",
                0,
            )

    def test_normalize_model_selection(self):
        result = self.service._normalize_model_selection(
            primary_model_key="arima",
            model_keys=["ets"],
            benchmark_model_keys=["prophet"],
            recommended_keys=["theta"],
        )
        self.assertEqual(result[:4], ["arima", "ets", "prophet", "theta"])

    def test_normalize_model_selection_dedupes(self):
        result = self.service._normalize_model_selection(
            primary_model_key="arima",
            model_keys=["arima"],
            benchmark_model_keys=None,
            recommended_keys=["arima"],
        )
        self.assertEqual(result, ["arima"])

    def test_normalize_model_selection_max_6(self):
        keys = list(range(10))
        result = self.service._normalize_model_selection(
            primary_model_key="a",
            model_keys=keys,
            benchmark_model_keys=[],
            recommended_keys=[],
        )
        self.assertTrue(len(result) <= 6)

    def test_normalize_model_selection_skips_falsy(self):
        result = self.service._normalize_model_selection(
            primary_model_key="arima",
            model_keys=[None, ""],
            benchmark_model_keys=["ets"],
            recommended_keys=[None],
        )
        self.assertEqual(result, ["arima", "ets"])

    def test_build_leaderboard_sorts_by_mape(self):
        results = [
            {
                "model_key": "b",
                "model_label": "B",
                "is_primary": False,
                "metrics": {"mape": 10.0},
                "prediction": {"prediction_id": "pb"},
                "train": {"model_id": "mb"},
            },
            {
                "model_key": "a",
                "model_label": "A",
                "is_primary": True,
                "metrics": {"mape": 3.0},
                "prediction": {"prediction_id": "pa"},
                "train": {"model_id": "ma"},
            },
        ]
        lb = self.service._build_leaderboard(results)
        self.assertEqual(lb[0]["model_key"], "a")
        self.assertEqual(lb[0]["rank"], 1)
        self.assertEqual(lb[1]["model_key"], "b")
        self.assertEqual(lb[1]["rank"], 2)

    def test_build_leaderboard_handles_inf_mape(self):
        results = [
            {
                "model_key": "x",
                "model_label": "X",
                "is_primary": False,
                "metrics": {},
                "prediction": {"prediction_id": "px"},
                "train": {"model_id": "mx"},
            },
        ]
        lb = self.service._build_leaderboard(results)
        self.assertEqual(len(lb), 1)


# ══════════════════════════════════════════════════════════════════════════════
# 6. Diagnostics Service Tests
# ══════════════════════════════════════════════════════════════════════════════


class TestSktimeDiagnosticsService(unittest.TestCase):
    def setUp(self):
        mock_utils = MagicMock()
        from backend.src.apps.market_data.infrastructure.market_sktime.diagnostics import SktimeDiagnosticsService

        self.service = SktimeDiagnosticsService(mock_utils)

    def test_build_diagnostics_summary_insufficient_data(self):
        train = {"fitted_points": []}  # empty -> residuals will be empty
        result = self.service.build_diagnostics_summary(train, ["2025-01"], [100.0])
        self.assertEqual(result["status"], "insufficient")
        self.assertEqual(result["residual_sample_size"], 0)
        self.assertIsInstance(result["warnings"], list)

    def test_build_diagnostics_summary_healthy(self):
        # Use >10 points so pacf has enough sample size (needs len(residuals) > 3*nlags).
        # Use valid month strings 01-12 only (no "13"-"15").
        n = 12
        months = [
            "2025-01",
            "2025-02",
            "2025-03",
            "2025-04",
            "2025-05",
            "2025-06",
            "2025-07",
            "2025-08",
            "2025-09",
            "2025-10",
            "2025-11",
            "2025-12",
        ]
        train = {
            "fitted_points": [{"timestamp": months[i % 12], "value": 99.9 + 0.01 * i} for i in range(n)],
        }
        ts = [months[i % 12] for i in range(n)]
        vals = [100.0 + 0.001 * i for i in range(n)]
        result = self.service.build_diagnostics_summary(train, ts, vals)
        self.assertIn(result["status"], ("healthy", "warning"))
        self.assertIn("distribution", result)
        self.assertIn("residual_bands", result)
        self.assertIsInstance(result["acf"], list)
        self.assertIsInstance(result["pacf"], list)
        self.assertIsInstance(result["residual_histogram"], list)

    def test_build_diagnostics_summary_single_point(self):
        train = {"fitted_points": [{"timestamp": "2025-01", "value": 99.0}]}
        result = self.service.build_diagnostics_summary(train, ["2025-01"], [100.0])
        self.assertIn(result["status"], ("insufficient", "healthy", "warning"))

    @patch("backend.src.apps.market_insight.infrastructure.analysis_engine.seasonal.decompose_series")
    def test_build_seasonal_decomposition_delegates(self, mock_decompose):
        # The lazy import is: from backend.src.apps.market_insight.infrastructure.analysis_engine.seasonal import decompose_series
        # Patch at the actual import path, NOT nested under diagnostics.
        mock_format = MagicMock(return_value={"result": "decomp"})
        type(mock_decompose.return_value).to_sktime_format = mock_format
        result = self.service.build_seasonal_decomposition_summary(["2025-01-01"], [100.0], "M")
        self.assertEqual(result["result"], "decomp")


# ══════════════════════════════════════════════════════════════════════════════
# 7. Forecast Service Tests
# ══════════════════════════════════════════════════════════════════════════════


class TestSktimeForecastService(unittest.TestCase):
    def setUp(self):
        mock_registry = MagicMock()
        mock_utils = MagicMock()
        from backend.src.apps.market_data.infrastructure.market_sktime.forecast import SktimeForecastService

        self.service = SktimeForecastService(registry_service=mock_registry, utils_service=mock_utils)

    def test_build_forecast_interval_payload_normal(self):
        pred = {
            "prediction_points": [{"timestamp": "2026-01", "value": 100.0}],
            "confidence_interval": [{"timestamp": "2026-01", "lower": 95.0, "upper": 105.0}],
        }
        result = self.service.build_forecast_interval_payload(pred)
        self.assertIsNotNone(result)
        self.assertAlmostEqual(result["point_forecast"], 100.0)
        self.assertAlmostEqual(result["lower_bound"], 95.0)
        self.assertAlmostEqual(result["interval_width"], 10.0)
        self.assertEqual(result["uncertainty_level"], "medium")

    def test_build_forecast_interval_payload_no_points(self):
        result = self.service.build_forecast_interval_payload({"prediction_points": []})
        self.assertIsNone(result)

    def test_build_forecast_interval_payload_uncertainty_low(self):
        pred = {
            "prediction_points": [{"timestamp": "2026-01", "value": 1000.0}],
            "confidence_interval": [{"timestamp": "2026-01", "lower": 997.0, "upper": 1003.0}],
        }
        result = self.service.build_forecast_interval_payload(pred)
        self.assertEqual(result["uncertainty_level"], "low")

    def test_build_forecast_interval_payload_uncertainty_high(self):
        pred = {
            "prediction_points": [{"timestamp": "2026-01", "value": 100.0}],
            "confidence_interval": [{"timestamp": "2026-01", "lower": 80.0, "upper": 120.0}],
        }
        result = self.service.build_forecast_interval_payload(pred)
        self.assertEqual(result["uncertainty_level"], "high")

    def test_build_forecast_interval_payload_no_interval(self):
        pred = {
            "prediction_points": [{"timestamp": "2026-01", "value": 50.0}],
            "confidence_interval": [],
        }
        result = self.service.build_forecast_interval_payload(pred)
        self.assertIsNotNone(result)
        self.assertEqual(result["lower_bound"], 50.0)
        self.assertEqual(result["upper_bound"], 50.0)

    def test_build_default_scenarios_three_scenarios(self):
        pred = {"prediction_points": [{"timestamp": "2026-01", "value": 200.0}]}
        scenarios = self.service.build_default_scenarios(pred)
        self.assertEqual(len(scenarios), 3)
        ids = {s["scenario_id"] for s in scenarios}
        self.assertEqual(ids, {"baseline", "optimistic", "pessimistic"})

    def test_baseline_scenario_value(self):
        pred = {"prediction_points": [{"timestamp": "2026-01", "value": 300.0}]}
        scenarios = self.service.build_default_scenarios(pred)
        baseline = next(s for s in scenarios if s["scenario_id"] == "baseline")
        self.assertAlmostEqual(baseline["result"]["point_forecast"], 300.0)

    def test_optimistic_scenario_delta(self):
        pred = {"prediction_points": [{"timestamp": "2026-01", "value": 100.0}]}
        scenarios = self.service.build_default_scenarios(pred)
        opt = next(s for s in scenarios if s["scenario_id"] == "optimistic")
        self.assertAlmostEqual(opt["result"]["delta_vs_baseline"], 3.0)
        self.assertAlmostEqual(opt["result"]["point_forecast"], 103.0)

    def test_pessimistic_scenario_delta(self):
        pred = {"prediction_points": [{"timestamp": "2026-01", "value": 100.0}]}
        scenarios = self.service.build_default_scenarios(pred)
        pes = next(s for s in scenarios if s["scenario_id"] == "pessimistic")
        self.assertAlmostEqual(pes["result"]["delta_vs_baseline"], -3.0)
        self.assertAlmostEqual(pes["result"]["point_forecast"], 97.0)

    def test_build_default_scenarios_empty_points(self):
        scenarios = self.service.build_default_scenarios({"prediction_points": []})
        baseline = next(s for s in scenarios if s["scenario_id"] == "baseline")
        self.assertAlmostEqual(baseline["result"]["point_forecast"], 0.0)

    def test_load_artifacts_path_check(self):
        # Should raise ValueError for paths outside ARTIFACT_DIR
        with self.assertRaises(ValueError) as ctx:
            self.service._load_artifacts("/etc/passwd")
        self.assertIn("禁止加载", str(ctx.exception))


# ══════════════════════════════════════════════════════════════════════════════
# 8. Result Service Tests
# ══════════════════════════════════════════════════════════════════════════════


class TestSktimeResultService(unittest.TestCase):
    """
    Result service uses store (module-level singleton from registry).
    Key challenge: PREDICTION_REGISTRY is a @property on SktimeStore, so we can't
    use patch.object(store, 'PREDICTION_REGISTRY', ...).

    Strategy: Patch `backend.src.apps.market_data.infrastructure.market_sktime.result.store` as a full MagicMock
    so all store.xxx calls go through our mock. Each test method gets its own
    patch context since we can't rely on setUp patches persisting.
    """

    def _make_svc(self, mock_store):
        """Create ResultService within an active store patch.

        IMPORTANT: Do NOT set any mock_store attributes here — each test method
        must configure its own mocks BEFORE calling _make_svc, to avoid
        overwriting test-specific configurations.
        """
        mock_fcst = MagicMock()
        mock_task = MagicMock()
        from backend.src.apps.market_data.infrastructure.market_sktime.result import SktimeResultService

        return SktimeResultService(forecast_service=mock_fcst, task_service=mock_task)

    # -- get_result --

    @patch(
        "backend.src.apps.market_data.infrastructure.market_sktime.result.TASK_REGISTRY",
        {"r1": {"result": {"key": "val"}}},
    )
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_get_result_from_task_registry(self, mock_store):
        svc = self._make_svc(mock_store)
        result = svc.get_result("r1")
        self.assertEqual(result["key"], "val")
        self.assertEqual(result["task_id"], "r1")

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.TASK_REGISTRY", {})
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_get_result_from_prediction_registry(self, mock_store):
        mock_store.PREDICTION_REGISTRY = {"p1": {"row": {"pid": "p1"}}}
        svc = self._make_svc(mock_store)
        result = svc.get_result("p1")
        self.assertEqual(result["pid"], "p1")

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.TASK_REGISTRY", {})
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_get_result_not_found_raises(self, mock_store):
        mock_store.PREDICTION_REGISTRY = {}
        svc = self._make_svc(mock_store)
        with self.assertRaises(ValueError):
            svc.get_result("nonexistent")

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.TASK_REGISTRY", {"r1": {"error": "fail"}})
    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_get_result_task_without_result_skips(self, mock_store):
        mock_store.PREDICTION_REGISTRY = {}
        svc = self._make_svc(mock_store)
        with self.assertRaises(ValueError):
            svc.get_result("r1")

    # -- build_chart_payload --

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_build_chart_payload_success(self, mock_store):
        mock_store.PREDICTION_REGISTRY = {
            "pred1": {
                "row": _make_prediction_row(),
                "history": [{"ts": "h"}],
            }
        }
        svc = self._make_svc(mock_store)
        result = svc.build_chart_payload("pred1")
        self.assertEqual(result["prediction_id"], "pred1")
        self.assertIn("chart", result)
        self.assertIn("history", result["chart"])
        self.assertIn("forecast", result["chart"])
        self.assertIn("hqchart", result["chart"])

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_build_chart_payload_not_found_raises(self, mock_store):
        mock_store.PREDICTION_REGISTRY = {}
        svc = self._make_svc(mock_store)
        with self.assertRaises(ValueError):
            svc.build_chart_payload("missing")

    # -- build_version_payloads --

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_build_version_payloads(self, mock_store):
        tr = _make_train_result()
        pr = {
            "prediction_id": "p1",
            "horizon": 6,
            "prediction_points": [{"timestamp": "2026-01", "value": 110.0}],
            "confidence_interval": [],
        }
        scenarios = [{"scenario_id": "base", "result": {"point_forecast": 110.0}}]
        mock_store.get_versions.return_value = [{"v": "data"}]
        mock_store.add_version = MagicMock()
        svc = self._make_svc(mock_store)
        versions = svc.build_version_payloads(
            task_id="t1", dataset_name="sales", train_result=tr, prediction_result=pr, scenarios=scenarios
        )
        mock_store.add_version.assert_called_once()
        self.assertEqual(versions, [{"v": "data"}])

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_build_version_payloads_empty_points(self, mock_store):
        tr = _make_train_result()
        pr = {"prediction_id": "p1", "horizon": 6, "prediction_points": [], "confidence_interval": []}
        mock_store.get_versions.return_value = []
        mock_store.add_version = MagicMock()
        svc = self._make_svc(mock_store)
        svc.build_version_payloads(task_id="t1", dataset_name="s", train_result=tr, prediction_result=pr, scenarios=[])

    # -- list_versions --

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_list_versions_delegates(self, mock_store):
        mock_store.get_versions.return_value = [{"vid": "v1"}]
        svc = self._make_svc(mock_store)
        result = svc.list_versions("r1")
        self.assertEqual(len(result), 1)

    # -- update_version --

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_update_version_label(self, mock_store):
        ver = {"version_id": "v1", "version_label": "old", "adopted": True, "note": ""}
        mock_store.get_versions.return_value = [ver]
        mock_store.update_version = MagicMock()
        svc = self._make_svc(mock_store)
        updated = svc.update_version("r1", "v1", {"version_label": "new-label"})
        self.assertEqual(updated["version_label"], "new-label")

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_update_version_adopted_sets_others_false(self, mock_store):
        v1 = {"version_id": "v1", "version_label": "a", "adopted": True, "note": ""}
        v2 = {"version_id": "v2", "version_label": "b", "adopted": True, "note": ""}
        mock_store.get_versions.return_value = [v1, v2]
        mock_store.update_version = MagicMock()
        svc = self._make_svc(mock_store)
        svc.update_version("r1", "v2", {"adopted": False})
        self.assertFalse(v1["adopted"])
        self.assertFalse(v2["adopted"])

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_update_version_note(self, mock_store):
        ver = {"version_id": "v1", "version_label": "a", "adopted": True, "note": ""}
        mock_store.get_versions.return_value = [ver]
        mock_store.update_version = MagicMock()
        svc = self._make_svc(mock_store)
        updated = svc.update_version("r1", "v1", {"note": "test note"})
        self.assertEqual(updated["note"], "test note")

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_update_version_not_found_raises(self, mock_store):
        mock_store.get_versions.return_value = []
        svc = self._make_svc(mock_store)
        with self.assertRaises(ValueError):
            svc.update_version("r1", "vx", {"note": "x"})

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_update_version_empty_label_skipped(self, mock_store):
        ver = {"version_id": "v1", "version_label": "old", "adopted": True, "note": ""}
        mock_store.get_versions.return_value = [ver]
        mock_store.update_version = MagicMock()
        svc = self._make_svc(mock_store)
        svc.update_version("r1", "v1", {"version_label": ""})
        self.assertEqual(ver["version_label"], "old")

    # -- build_bias_reviews --

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_build_bias_reviews_normal(self, mock_store):
        tr = _make_train_result(model_label="ARIMA")
        pr = {"prediction_points": [{"timestamp": "2026-01", "value": 150.0}]}
        mock_store.put_bias_review = MagicMock()
        svc = self._make_svc(mock_store)
        reviews = svc.build_bias_reviews(task_id="t1", prediction_result=pr, train_result=tr)
        self.assertEqual(len(reviews), 1)
        self.assertIn("review_id", reviews[0])
        self.assertAlmostEqual(reviews[0]["predicted_value"], 150.0)
        self.assertEqual(reviews[0]["direction"], "flat")

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_build_bias_reviews_empty_points(self, mock_store):
        tr = _make_train_result()
        pr = {"prediction_points": []}
        svc = self._make_svc(mock_store)
        reviews = svc.build_bias_reviews(task_id="t1", prediction_result=pr, train_result=tr)
        self.assertEqual(reviews, [])

    # -- list_bias_reviews --

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_list_bias_reviews_no_versions(self, mock_store):
        mock_store.get_versions.return_value = []
        svc = self._make_svc(mock_store)
        result = svc.list_bias_reviews("r1")
        self.assertEqual(result, [])

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_list_bias_reviews_with_versions(self, mock_store):
        mock_store.get_versions.return_value = [{"version_id": "v1"}, {"version_id": "v2"}]
        mock_store.list_bias_reviews_by_version_ids.return_value = [{"review_id": "br1"}]
        svc = self._make_svc(mock_store)
        result = svc.list_bias_reviews("r1")
        self.assertEqual(len(result), 1)

    # -- update_bias_review --

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_update_bias_review_actual_value(self, mock_store):
        review = {
            "review_id": "br1",
            "predicted_value": 110.0,
            "actual_value": None,
            "error_value": None,
            "abs_error_value": None,
            "ape": None,
            "direction": "flat",
            "root_causes": [],
            "notes": "",
            "improvement_actions": [],
            "reviewed_at": None,
        }
        mock_store.get_bias_review.return_value = review
        mock_store.update_bias_review = MagicMock()
        svc = self._make_svc(mock_store)
        updated = svc.update_bias_review("br1", {"actual_value": 105.0})
        self.assertAlmostEqual(updated["actual_value"], 105.0)
        self.assertAlmostEqual(updated["error_value"], 5.0)
        self.assertAlmostEqual(updated["abs_error_value"], 5.0)
        self.assertAlmostEqual(updated["ape"], 4.761904761904762, places=5)
        self.assertEqual(updated["direction"], "over")

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_update_bias_review_under_direction(self, mock_store):
        review = {
            "review_id": "br1",
            "predicted_value": 100.0,
            "actual_value": None,
            "error_value": None,
            "abs_error_value": None,
            "ape": None,
            "direction": "flat",
            "root_causes": [],
            "notes": "",
            "improvement_actions": [],
            "reviewed_at": None,
        }
        mock_store.get_bias_review.return_value = review
        mock_store.update_bias_review = MagicMock()
        svc = self._make_svc(mock_store)
        updated = svc.update_bias_review("br1", {"actual_value": 110.0})
        self.assertEqual(updated["direction"], "under")

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_update_bias_review_flat_direction(self, mock_store):
        # Use exactly equal values so abs_error == 0.0 -> flat direction
        review = {
            "review_id": "br1",
            "predicted_value": 100.0,
            "actual_value": None,
            "error_value": None,
            "abs_error_value": None,
            "ape": None,
            "direction": "flat",
            "root_causes": [],
            "notes": "",
            "improvement_actions": [],
            "reviewed_at": None,
        }
        mock_store.get_bias_review.return_value = review
        mock_store.update_bias_review = MagicMock()
        svc = self._make_svc(mock_store)
        updated = svc.update_bias_review("br1", {"actual_value": 100.0})
        self.assertEqual(updated["direction"], "flat")

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_update_bias_review_zero_actual(self, mock_store):
        review = {
            "review_id": "br1",
            "predicted_value": 100.0,
            "actual_value": None,
            "error_value": None,
            "abs_error_value": None,
            "ape": None,
            "direction": "flat",
            "root_causes": [],
            "notes": "",
            "improvement_actions": [],
            "reviewed_at": None,
        }
        mock_store.get_bias_review.return_value = review
        mock_store.update_bias_review = MagicMock()
        svc = self._make_svc(mock_store)
        updated = svc.update_bias_review("br1", {"actual_value": 0.0})
        self.assertIsNone(updated["ape"])

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_update_bias_review_root_causes_and_notes(self, mock_store):
        review = {
            "review_id": "br1",
            "predicted_value": 100.0,
            "actual_value": 100.0,
            "error_value": 0.0,
            "abs_error_value": 0.0,
            "ape": 0.0,
            "direction": "flat",
            "root_causes": [],
            "notes": "",
            "improvement_actions": [],
            "reviewed_at": None,
        }
        mock_store.get_bias_review.return_value = review
        mock_store.update_bias_review = MagicMock()
        svc = self._make_svc(mock_store)
        updated = svc.update_bias_review(
            "br1",
            {
                "root_causes": ["seasonality"],
                "notes": "checked",
                "improvement_actions": ["retrain"],
            },
        )
        self.assertEqual(updated["root_causes"], ["seasonality"])
        self.assertEqual(updated["notes"], "checked")
        self.assertEqual(updated["improvement_actions"], ["retrain"])

    @patch("backend.src.apps.market_data.infrastructure.market_sktime.result.store")
    def test_update_bias_review_not_found_raises(self, mock_store):
        mock_store.get_bias_review.return_value = None
        svc = self._make_svc(mock_store)
        with self.assertRaises(ValueError):
            svc.update_bias_review("missing", {"actual_value": 100.0})


# ══════════════════════════════════════════════════════════════════════════════
# 9. Backtest Service Tests
# ══════════════════════════════════════════════════════════════════════════════


class TestSktimeBacktestService(unittest.TestCase):
    def setUp(self):
        self.mock_forecast = MagicMock()
        from backend.src.apps.market_data.infrastructure.market_sktime.backtest import SktimeBacktestService

        self.service = SktimeBacktestService(forecast_service=self.mock_forecast)

    # -- _score_backtest_windows --

    def test_score_backtest_windows_normal(self):
        windows = [
            {"ape": 5.0},
            {"ape": 7.0},
            {"ape": 3.0},
            {"ape": 6.0},
        ]
        score, mean_ape, vol = self.service._score_backtest_windows(windows)
        self.assertAlmostEqual(mean_ape, 5.25, places=2)
        self.assertGreater(score, 85)
        self.assertIsInstance(vol, float)

    def test_score_backtest_windows_single(self):
        windows = [{"ape": 10.0}]
        score, mean_ape, vol = self.service._score_backtest_windows(windows)
        self.assertAlmostEqual(mean_ape, 10.0)
        self.assertAlmostEqual(vol, 0.0)

    def test_score_backtest_windows_empty(self):
        score, mean_ape, vol = self.service._score_backtest_windows([])
        self.assertIsNone(score)
        self.assertIsNone(mean_ape)
        self.assertIsNone(vol)

    def test_score_backtest_windows_all_none_ape(self):
        windows = [{"ape": None}, {"ape": None}]
        score, mean_ape, vol = self.service._score_backtest_windows(windows)
        self.assertIsNone(score)

    def test_score_backtest_windows_high_volatility(self):
        windows = [{"ape": 1.0}, {"ape": 20.0}]
        score, mean_ape, vol = self.service._score_backtest_windows(windows)
        self.assertGreater(vol, 5.0)

    # -- _aggregate_horizon_metrics --

    def test_aggregate_horizon_metrics_normal(self):
        windows = [
            {
                "horizon_metrics": [
                    {"step": 1, "abs_error": 2.0, "ape": 5.0},
                    {"step": 2, "abs_error": 3.0, "ape": 7.0},
                ],
            },
            {
                "horizon_metrics": [
                    {"step": 1, "abs_error": 1.0, "ape": 3.0},
                    {"step": 2, "abs_error": 4.0, "ape": 9.0},
                ],
            },
        ]
        result = self.service._aggregate_horizon_metrics(windows, horizon=2)
        self.assertEqual(len(result), 2)
        step1 = next(r for r in result if r["step"] == 1)
        step2 = next(r for r in result if r["step"] == 2)
        self.assertAlmostEqual(step1["mae"], 1.5)
        self.assertAlmostEqual(step1["mape"], 4.0)
        self.assertAlmostEqual(step2["mae"], 3.5)
        self.assertAlmostEqual(step2["mape"], 8.0)

    def test_aggregate_horizon_metrics_empty_windows(self):
        result = self.service._aggregate_horizon_metrics([], horizon=3)
        self.assertEqual(len(result), 3)
        for r in result:
            self.assertIsNone(r["mae"])

    def test_aggregate_horizon_metrics_partial_steps(self):
        windows = [
            {"horizon_metrics": [{"step": 1, "abs_error": 5.0, "ape": 10.0}]},
        ]
        result = self.service._aggregate_horizon_metrics(windows, horizon=2)
        self.assertEqual(result[0]["mae"], 5.0)
        self.assertIsNone(result[1]["mae"])

    def test_aggregate_horizon_metrics_missing_horizon_metrics(self):
        windows = [{}]
        result = self.service._aggregate_horizon_metrics(windows, horizon=1)
        self.assertIsNone(result[0]["mae"])

    def test_aggregate_horizon_metrics_none_abs_errors(self):
        windows = [
            {"horizon_metrics": [{"step": 1, "abs_error": None, "ape": None}]},
        ]
        result = self.service._aggregate_horizon_metrics(windows, horizon=1)
        self.assertIsNone(result[0]["mae"])
        self.assertIsNone(result[0]["mape"])

    # -- resolve_recommended_row --

    def test_resolve_recommended_row_from_compare_models(self):
        leaderboard = [
            {"model_key": "a", "metrics": {"mape": 10.0}},
            {"model_key": "b", "metrics": {"mape": 5.0}},
        ]
        backtest = {
            "compare_models": [
                {"model_key": "a", "stability_score": 70.0, "aggregate": {"mape": 8.0}},
                {"model_key": "b", "stability_score": 90.0, "aggregate": {"mape": 4.0}},
            ],
        }
        result = self.service.resolve_recommended_row(leaderboard, backtest)
        self.assertEqual(result["model_key"], "b")

    def test_resolve_recommended_row_fallback_first_leaderboard(self):
        leaderboard = [{"model_key": "x", "metrics": {"mape": 3.0}}]
        backtest = {"compare_models": []}
        result = self.service.resolve_recommended_row(leaderboard, backtest)
        self.assertEqual(result["model_key"], "x")

    def test_resolve_recommended_row_empty_both(self):
        result = self.service.resolve_recommended_row([], {"compare_models": []})
        self.assertIsNone(result)

    def test_resolve_recommended_row_uses_metrics_when_compare_mape_none(self):
        leaderboard = [
            {"model_key": "a", "metrics": {"mape": 3.0}},
            {"model_key": "b", "metrics": {"mape": 8.0}},
        ]
        backtest = {
            "compare_models": [
                {"model_key": "a", "stability_score": 50.0, "aggregate": {}},
                {"model_key": "b", "stability_score": 60.0, "aggregate": {}},
            ],
        }
        result = self.service.resolve_recommended_row(leaderboard, backtest)
        self.assertEqual(result["model_key"], "a")

    def test_resolve_recommended_row_stability_as_tiebreaker(self):
        leaderboard = [
            {"model_key": "a", "metrics": {"mape": 5.0}},
            {"model_key": "b", "metrics": {"mape": 5.0}},
        ]
        backtest = {
            "compare_models": [
                {"model_key": "a", "stability_score": 60.0, "aggregate": {"mape": 5.0}},
                {"model_key": "b", "stability_score": 80.0, "aggregate": {"mape": 5.0}},
            ],
        }
        result = self.service.resolve_recommended_row(leaderboard, backtest)
        self.assertEqual(result["model_key"], "b")

    # -- build_recommendation_reason --

    def test_recommendation_reason_with_backtest_data(self):
        row = {"model_key": "arima", "metrics": {"mape": 4.2}}
        backtest = {
            "compare_models": [
                {
                    "model_key": "arima",
                    "stability_score": 88.5,
                    "aggregate": {"mape": 3.8},
                }
            ],
        }
        reason = self.service.build_recommendation_reason(row, backtest)
        self.assertIn("MAPE", reason)
        self.assertIn("稳定性", reason)

    def test_recommendation_reason_fallback_to_metrics(self):
        row = {"model_key": "ets", "metrics": {"mape": 6.5}}
        reason = self.service.build_recommendation_reason(row, {"compare_models": []})
        self.assertIn("MAPE", reason)
        self.assertIn("6.5", str(reason))

    def test_recommendation_reason_generic_fallback(self):
        row = {"model_key": "x", "metrics": {}}
        reason = self.service.build_recommendation_reason(row, {"compare_models": []})
        self.assertIn("综合表现最佳", reason)

    def test_recommendation_reason_none_row(self):
        reason = self.service.build_recommendation_reason(None, {})
        self.assertIsNone(reason)

    # -- build_backtest_summary disabled --

    def test_build_backtest_summary_disabled(self):
        result = self.service.build_backtest_summary(
            timestamps=[],
            values=[],
            frequency="M",
            forecast_horizon=3,
            multi_model_results=[],
            backtest_config={"enabled": False},
            request_context=None,
        )
        self.assertFalse(result["enabled"])
        self.assertEqual(result["window_count"], 0)

    def test_build_backtest_summary_small_sample(self):
        result = self.service.build_backtest_summary(
            timestamps=["2025-01"] * 10,
            values=[1.0] * 10,
            frequency="M",
            forecast_horizon=3,
            multi_model_results=[],
            backtest_config={},
            request_context=None,
        )
        self.assertTrue(result["enabled"])
        self.assertEqual(result["window_count"], 0)
        self.assertIn("样本不足", result["summary"])

    # -- build_backtest_windows basic logic --

    def test_build_backtest_windows_too_short(self):
        result = self.service.build_backtest_windows(
            timestamps=["2025-01"] * 5,
            values=[float(i) for i in range(5)],
            frequency="M",
            model_key="arima",
            hyperparams=None,
            exogenous=None,
            mode="expanding",
            horizon=3,
            window_size=10,
            step_size=1,
            max_windows=10,
        )
        self.assertEqual(result, [])

    def test_build_backtest_windows_calls_forecast(self):
        ts = [str(i) for i in range(25)]
        vals = [float(i) for i in range(25)]
        self.mock_forecast.train_model.return_value = {"model_id": "m1"}
        self.mock_forecast.predict.return_value = {
            "prediction_points": [{"value": 20.0}, {"value": 21.0}, {"value": 22.0}],
        }
        result = self.service.build_backtest_windows(
            timestamps=ts,
            values=vals,
            frequency="M",
            model_key="arima",
            hyperparams=None,
            exogenous=None,
            mode="expanding",
            horizon=3,
            window_size=12,
            step_size=3,
            max_windows=5,
        )
        self.assertGreaterEqual(self.mock_forecast.train_model.call_count, 1)
        if result:
            win = result[0]
            self.assertIn("index", win)
            self.assertIn("actual", win)
            self.assertIn("forecast", win)
            self.assertIn("ape", win)
            self.assertIn("horizon_metrics", win)
            self.assertIn("aggregate", win)

    def test_build_backtest_windows_max_windows_truncated(self):
        ts = [str(i) for i in range(100)]
        vals = [float(i) for i in range(100)]
        self.mock_forecast.train_model.return_value = {"model_id": "m1"}
        self.mock_forecast.predict.return_value = {
            "prediction_points": [{"value": 50.0}] * 3,
        }
        result = self.service.build_backtest_windows(
            timestamps=ts,
            values=vals,
            frequency="D",
            model_key="arima",
            hyperparams=None,
            exogenous=None,
            mode="sliding",
            horizon=1,
            window_size=20,
            step_size=1,
            max_windows=3,
        )
        self.assertLessEqual(len(result), 3)

    def test_build_backtest_windows_exception_in_forecast_continues(self):
        ts = [str(i) for i in range(30)]
        vals = [float(i) for i in range(30)]
        self.mock_forecast.train_model.side_effect = RuntimeError("fail")
        result = self.service.build_backtest_windows(
            timestamps=ts,
            values=vals,
            frequency="M",
            model_key="arima",
            hyperparams=None,
            exogenous=None,
            mode="expanding",
            horizon=1,
            window_size=12,
            step_size=1,
            max_windows=5,
        )
        self.assertEqual(result, [])

    def test_build_backtest_windows_sliding_mode_start_index(self):
        ts = [str(i) for i in range(30)]
        vals = [float(i) for i in range(30)]
        call_log = []

        def capture_train(*args, **kwargs):
            call_log.append(kwargs.get("timestamps"))
            return {"model_id": "m1"}

        self.mock_forecast.train_model.side_effect = capture_train
        self.mock_forecast.predict.return_value = {
            "prediction_points": [{"value": 18.0}],
        }
        self.service.build_backtest_windows(
            timestamps=ts,
            values=vals,
            frequency="M",
            model_key="arima",
            hyperparams=None,
            exogenous=None,
            mode="sliding",
            horizon=1,
            window_size=12,
            step_size=1,
            max_windows=2,
        )
        if call_log:
            first_call_ts = call_log[0]
            self.assertEqual(len(first_call_ts), 12)

    # -- build_backtest_summary full path --

    def test_build_backtest_summary_multi_model(self):
        ts = [str(i) for i in range(48)]
        vals = [float(i + 100) for i in range(48)]
        self.mock_forecast.train_model.return_value = {"model_id": "m1", "normalized_params": {"order": (1, 0, 1)}}
        self.mock_forecast.predict.return_value = {
            "prediction_points": [{"value": 147.0}, {"value": 148.0}, {"value": 149.0}],
        }
        multi_results = [
            {
                "model_key": "arima",
                "model_label": "ARIMA",
                "train": {"normalized_params": {"order": (1, 0, 1)}},
                "supports_exogenous": False,
            },
        ]
        result = self.service.build_backtest_summary(
            timestamps=ts,
            values=vals,
            frequency="M",
            forecast_horizon=6,
            multi_model_results=multi_results,
            backtest_config={},
            request_context=None,
        )
        self.assertTrue(result["enabled"])
        self.assertIn("windows", result)
        self.assertIn("compare_models", result)
        self.assertEqual(len(result["compare_models"]), 1)


if __name__ == "__main__":
    unittest.main()
