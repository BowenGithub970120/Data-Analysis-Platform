"""
Tests for MarketSktimeService
"""

from unittest.mock import MagicMock, patch


class TestMarketSktimeService:
    """Test MarketSktimeService class"""

    def test_init(self):
        """Test service initialization"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        assert service._catalog is None
        assert service._data is None
        assert service._analyze is None
        assert service._forecast is None
        assert service._impulse is None
        assert service._result is None
        assert service._task is None
        assert service._template is None
        assert service._recommend is None
        assert service._export is None
        assert service._backtest is None
        assert service.repository is not None

    def test_delayed_load_catalog(self):
        """Test lazy loading of catalog property"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()

        with patch("backend.src.apps.market_data.infrastructure.market_sktime_service.get_catalog_service") as mock_get:
            mock_catalog = MagicMock()
            mock_catalog.get_model_catalog.return_value = [{"name": "ARIMA"}]
            mock_get.return_value = mock_catalog

            result = service.catalog
            assert result == mock_catalog
            assert service._catalog == mock_catalog

    def test_delayed_load_data(self):
        """Test lazy loading of data property"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()

        with patch("backend.src.apps.market_data.infrastructure.market_sktime_service.get_data_service") as mock_get:
            mock_data = MagicMock()
            mock_data.get_market_data.return_value = {"data": []}
            mock_get.return_value = mock_data

            result = service.data
            assert result == mock_data
            assert service._data == mock_data

    def test_delayed_load_forecast(self):
        """Test lazy loading of forecast property"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()

        with patch(
            "backend.src.apps.market_data.infrastructure.market_sktime_service.get_forecast_service"
        ) as mock_get:
            mock_forecast = MagicMock()
            mock_forecast.train_model.return_value = {"model_id": "test"}
            mock_get.return_value = mock_forecast

            result = service.forecast
            assert result == mock_forecast
            assert service._forecast == mock_forecast

    def test_delayed_load_impulse(self):
        """Test lazy loading of impulse property"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()

        with patch("backend.src.apps.market_data.infrastructure.market_sktime_service.get_impulse_service") as mock_get:
            mock_impulse = MagicMock()
            mock_impulse.impulse_analysis.return_value = {"result": {}}
            mock_get.return_value = mock_impulse

            result = service.impulse
            assert result == mock_impulse
            assert service._impulse == mock_impulse

    def test_delayed_load_result(self):
        """Test lazy loading of result property"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()

        with patch("backend.src.apps.market_data.infrastructure.market_sktime_service.get_result_service") as mock_get:
            mock_result = MagicMock()
            mock_result.get_result.return_value = {"id": "123"}
            mock_get.return_value = mock_result

            result = service.result
            assert result == mock_result
            assert service._result == mock_result

    def test_delayed_load_task(self):
        """Test lazy loading of task property"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()

        with patch("backend.src.apps.market_data.infrastructure.market_sktime_service.get_task_service") as mock_get:
            mock_task = MagicMock()
            mock_task.get_task.return_value = {"task_id": "456"}
            mock_get.return_value = mock_task

            result = service.task
            assert result == mock_task
            assert service._task == mock_task

    def test_delayed_load_template(self):
        """Test lazy loading of template property"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()

        with patch(
            "backend.src.apps.market_data.infrastructure.market_sktime_service.get_template_service"
        ) as mock_get:
            mock_template = MagicMock()
            mock_template.list_templates.return_value = []
            mock_get.return_value = mock_template

            result = service.template
            assert result == mock_template
            assert service._template == mock_template

    def test_delayed_load_recommend(self):
        """Test lazy loading of recommend property"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()

        with patch(
            "backend.src.apps.market_data.infrastructure.market_sktime_service.get_recommend_service"
        ) as mock_get:
            mock_recommend = MagicMock()
            mock_recommend.get_overview.return_value = {"overview": {}}
            mock_get.return_value = mock_recommend

            result = service.recommend
            assert result == mock_recommend
            assert service._recommend == mock_recommend

    def test_delayed_load_export(self):
        """Test lazy loading of export property"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()

        with patch("backend.src.apps.market_data.infrastructure.market_sktime_service.get_export_service") as mock_get:
            mock_export = MagicMock()
            mock_export.export_result_artifact.return_value = {"path": "/test"}
            mock_get.return_value = mock_export

            result = service.export
            assert result == mock_export
            assert service._export == mock_export

    def test_delayed_load_backtest(self):
        """Test lazy loading of backtest property"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()

        with patch(
            "backend.src.apps.market_data.infrastructure.market_sktime_service.get_backtest_service"
        ) as mock_get:
            mock_backtest = MagicMock()
            mock_backtest.run_backtest.return_value = {"result": {}}
            mock_get.return_value = mock_backtest

            result = service.backtest
            assert result == mock_backtest
            assert service._backtest == mock_backtest

    # ── Catalog proxy methods ─────────────────────────────────────────────────

    def test_get_model_catalog(self):
        """Test get_model_catalog proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_catalog = MagicMock()
        mock_catalog.get_model_catalog.return_value = [{"name": "ARIMA"}, {"name": "Prophet"}]
        service._catalog = mock_catalog

        result = service.get_model_catalog()
        assert result == [{"name": "ARIMA"}, {"name": "Prophet"}]

    def test_get_model_list(self):
        """Test get_model_list proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_catalog = MagicMock()
        mock_catalog.get_model_list.return_value = [{"name": "ARIMA"}]
        service._catalog = mock_catalog

        result = service.get_model_list()
        assert result == [{"name": "ARIMA"}]

    def test_get_model_schema(self):
        """Test get_model_schema proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_catalog = MagicMock()
        mock_catalog.get_model_schema.return_value = {"name": "ARIMA", "params": {}}
        service._catalog = mock_catalog

        result = service.get_model_schema("arima")
        assert result == {"name": "ARIMA", "params": {}}

    def test_get_health_status(self):
        """Test get_health_status proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_catalog = MagicMock()
        mock_catalog.get_health_status.return_value = {"status": "healthy"}
        service._catalog = mock_catalog

        result = service.get_health_status()
        assert result == {"status": "healthy"}

    # ── Data proxy methods ───────────────────────────────────────────────────

    def test_get_market_data(self):
        """Test get_market_data proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_data = MagicMock()
        mock_data.get_market_data.return_value = {"prices": []}
        service._data = mock_data

        result = service.get_market_data("akshare", "000001.SZ", "2024-01-01", "2024-12-31", "1d")
        assert result == {"prices": []}

    def test_get_project_series(self):
        """Test get_project_series proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_data = MagicMock()
        mock_data.get_project_series.return_value = {"data": []}
        service._data = mock_data

        result = service.get_project_series("source", "close", None, None, None, None, "1d")
        assert result == {"data": []}

    def test_preview_project_series(self):
        """Test preview_project_series proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_data = MagicMock()
        mock_data.preview_project_series.return_value = {"preview": []}
        service._data = mock_data

        result = service.preview_project_series("source", "close", None, None, None, None, "1d")
        assert result == {"preview": []}

    def test_test_project_source(self):
        """Test test_project_source proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_data = MagicMock()
        mock_data.test_project_source.return_value = {"ok": True}
        service._data = mock_data

        result = service.test_project_source("source", "000001.SZ")
        assert result == {"ok": True}

    # ── Analyze proxy methods ─────────────────────────────────────────────────

    def test_submit_analyze_task(self):
        """Test submit_analyze_task proxy with lazy init"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        with patch("backend.src.apps.market_data.infrastructure.market_sktime_service.get_analyze_service") as mock_get:
            mock_analyze = MagicMock()
            mock_analyze.submit_analyze_task.return_value = {"task_id": "123"}
            mock_get.return_value = mock_analyze

            result = service.submit_analyze_task(symbol="000001.SZ")
            assert result == {"task_id": "123"}
            assert service._analyze == mock_analyze

    def test_submit_analyze_task_cached(self):
        """Test submit_analyze_task uses cached analyze service"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_analyze = MagicMock()
        mock_analyze.submit_analyze_task.return_value = {"task_id": "456"}
        service._analyze = mock_analyze

        result = service.submit_analyze_task(symbol="000001.SZ")
        assert result == {"task_id": "456"}

    def test_preprocess_series(self):
        """Test preprocess_series proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_analyze = MagicMock()
        mock_analyze.preprocess_series.return_value = {"data": []}
        service._analyze = mock_analyze

        result = service.preprocess_series(data=[1, 2, 3])
        assert result == {"data": []}

    def test_analyze(self):
        """Test analyze proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_analyze = MagicMock()
        mock_analyze.analyze.return_value = {"result": "ok"}
        service._analyze = mock_analyze

        result = service.analyze(symbol="000001.SZ")
        assert result == {"result": "ok"}

    # ── Forecast proxy methods ───────────────────────────────────────────────

    def test_train_model(self):
        """Test train_model proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_forecast = MagicMock()
        mock_forecast.train_model.return_value = {"model_id": "m1"}
        service._forecast = mock_forecast

        result = service.train_model(symbol="000001.SZ")
        assert result == {"model_id": "m1"}

    def test_predict(self):
        """Test predict proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_forecast = MagicMock()
        mock_forecast.predict.return_value = {"forecast": [100, 101]}
        service._forecast = mock_forecast

        result = service.predict(model_id="m1", horizon=5)
        assert result == {"forecast": [100, 101]}

    def test_build_forecast_interval_payload(self):
        """Test build_forecast_interval_payload proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_forecast = MagicMock()
        mock_forecast.build_forecast_interval_payload.return_value = {"intervals": []}
        service._forecast = mock_forecast

        result = service.build_forecast_interval_payload({"prediction": "data"})
        assert result == {"intervals": []}

    def test_build_default_scenarios(self):
        """Test build_default_scenarios proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_forecast = MagicMock()
        mock_forecast.build_default_scenarios.return_value = [{"scenario": "bull"}]
        service._forecast = mock_forecast

        result = service.build_default_scenarios({"prediction": "data"})
        assert result == [{"scenario": "bull"}]

    # ── Impulse proxy methods ────────────────────────────────────────────────

    def test_impulse_analysis(self):
        """Test impulse_analysis proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_impulse = MagicMock()
        mock_impulse.impulse_analysis.return_value = {"impulse": "result"}
        service._impulse = mock_impulse

        result = service.impulse_analysis(symbol="000001.SZ")
        assert result == {"impulse": "result"}

    # ── Result proxy methods ────────────────────────────────────────────────

    def test_get_result(self):
        """Test get_result proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_result = MagicMock()
        mock_result.get_result.return_value = {"id": "123"}
        service._result = mock_result

        result = service.get_result("123")
        assert result == {"id": "123"}

    def test_build_chart_payload(self):
        """Test build_chart_payload proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_result = MagicMock()
        mock_result.build_chart_payload.return_value = {"chart": "data"}
        service._result = mock_result

        result = service.build_chart_payload("123")
        assert result == {"chart": "data"}

    def test_export_result_artifact(self):
        """Test export_result_artifact proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_export = MagicMock()
        mock_export.export_result_artifact.return_value = {"path": "/export/123"}
        service._export = mock_export

        result = service.export_result_artifact("123", "chart")
        assert result == {"path": "/export/123"}

    def test_build_version_payloads(self):
        """Test build_version_payloads proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_result = MagicMock()
        mock_result.build_version_payloads.return_value = [{"version": "v1"}]
        service._result = mock_result

        result = service.build_version_payloads(result_id="123")
        assert result == [{"version": "v1"}]

    def test_list_versions(self):
        """Test list_versions proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_result = MagicMock()
        mock_result.list_versions.return_value = [{"id": "v1"}, {"id": "v2"}]
        service._result = mock_result

        result = service.list_versions("123")
        assert len(result) == 2

    def test_update_version(self):
        """Test update_version proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_result = MagicMock()
        mock_result.update_version.return_value = {"updated": True}
        service._result = mock_result

        result = service.update_version("123", "v1", {"data": "new"})
        assert result == {"updated": True}

    def test_build_bias_reviews(self):
        """Test build_bias_reviews proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_result = MagicMock()
        mock_result.build_bias_reviews.return_value = [{"bias": "review1"}]
        service._result = mock_result

        result = service.build_bias_reviews(result_id="123")
        assert result == [{"bias": "review1"}]

    def test_list_bias_reviews(self):
        """Test list_bias_reviews proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_result = MagicMock()
        mock_result.list_bias_reviews.return_value = []
        service._result = mock_result

        result = service.list_bias_reviews("123")
        assert result == []

    def test_update_bias_review(self):
        """Test update_bias_review proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_result = MagicMock()
        mock_result.update_bias_review.return_value = {"ok": True}
        service._result = mock_result

        result = service.update_bias_review("review1", {"approved": True})
        assert result == {"ok": True}

    # ── Task proxy methods ───────────────────────────────────────────────────

    def test_get_task(self):
        """Test get_task proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_task = MagicMock()
        mock_task.get_task.return_value = {"task_id": "task1", "status": "running"}
        service._task = mock_task

        result = service.get_task("task1")
        assert result == {"task_id": "task1", "status": "running"}

    # ── Template proxy methods ───────────────────────────────────────────────

    def test_list_templates(self):
        """Test list_templates proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_template = MagicMock()
        mock_template.list_templates.return_value = [{"name": "template1"}]
        service._template = mock_template

        result = service.list_templates()
        assert result == [{"name": "template1"}]

    def test_list_templates_with_context(self):
        """Test list_templates with request_context"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_template = MagicMock()
        mock_template.list_templates.return_value = []
        service._template = mock_template

        _result = service.list_templates(request_context={"user_id": "123"})
        mock_template.list_templates.assert_called_once_with({"user_id": "123"})

    def test_list_impulse_scenarios(self):
        """Test list_impulse_scenarios proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_template = MagicMock()
        mock_template.list_impulse_scenarios.return_value = [{"scenario": "shock"}]
        service._template = mock_template

        result = service.list_impulse_scenarios()
        assert result == [{"scenario": "shock"}]

    def test_save_impulse_scenario(self):
        """Test save_impulse_scenario proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_template = MagicMock()
        mock_template.save_impulse_scenario.return_value = {"saved": True}
        service._template = mock_template

        result = service.save_impulse_scenario(name="test", data={})
        assert result == {"saved": True}

    def test_save_template(self):
        """Test save_template proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_template = MagicMock()
        mock_template.save_template.return_value = {"id": "t1"}
        service._template = mock_template

        result = service.save_template(name="my_template")
        assert result == {"id": "t1"}

    # ── Recommend proxy methods ─────────────────────────────────────────────

    def test_get_overview(self):
        """Test get_overview proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_recommend = MagicMock()
        mock_recommend.get_overview.return_value = {"total_models": 10}
        service._recommend = mock_recommend

        result = service.get_overview()
        assert result == {"total_models": 10}

    def test_recommend_models_by_scenario(self):
        """Test recommend_models_by_scenario proxy"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        service = MarketSktimeService()
        mock_recommend = MagicMock()
        mock_recommend.recommend_models_by_scenario.return_value = {"recommended": ["ARIMA"]}
        service._recommend = mock_recommend

        result = service.recommend_models_by_scenario(scenario="trend")
        assert result == {"recommended": ["ARIMA"]}

    # ── Backward compatibility ───────────────────────────────────────────────

    def test_market_sktime_facade_alias(self):
        """Test MarketSktimeFacade is alias for MarketSktimeService"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import (
            MarketSktimeFacade,
            MarketSktimeService,
        )

        assert MarketSktimeFacade is MarketSktimeService

    def test_market_sktime_service_singleton(self):
        """Test market_sktime_service singleton instance"""
        from backend.src.apps.market_data.infrastructure.market_sktime_service import (
            MarketSktimeService,
            market_sktime_service,
        )

        assert isinstance(market_sktime_service, MarketSktimeService)
