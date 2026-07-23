#!/usr/bin/env python
"""Part 2: registry, forecast, backtest tests"""

from pathlib import Path

path = str(Path(__file__).resolve().parent / "test_services_sktime_boost.py")

part2 = """

# ============================================================
# 2. ModelRecord 和 SktimeStore (registry.py)
# ============================================================

class TestModelRecord:
    def test_create(self):
        from backend.services.market_sktime.registry import ModelRecord
        r = ModelRecord(model_id="t001",dataset_name="ds",series_name="s",model_name="arima",model_label="ARIMA",frequency="M",forecast_horizon=6,timestamps=["t1"],values=[1.0],best_params={},metrics={},finance_metrics={},fitted_at="now",artifact_path="/tmp/a.pkl",params={})
        assert r.model_id=="t001" and r.model_name=="arima"


class TestSktimeStoreInit:
    def test_init(self):
        from backend.services.market_sktime.registry import SktimeStore
        s = SktimeStore()
        assert s._loaded is False and s._model_cache=={}

    def test_ensure_loaded_flag(self):
        from backend.services.market_sktime.registry import SktimeStore
        s = SktimeStore()
        s._ensure_loaded()
        assert s._loaded is True

    def test_no_duplicate_load(self):
        from backend.services.market_sktime.registry import SktimeStore
        s = SktimeStore()
        s._loaded = True
        s._ensure_loaded()

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_first_load_calls_db(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        s = SktimeStore()
        s._ensure_loaded()
        m.assert_called_once()


class TestSktimeStoreModelCRUD:
    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_get_nonexistent(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        assert SktimeStore().get_model("x") is None

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_put_and_get(self, m):
        from backend.services.market_sktime.registry import SktimeStore, ModelRecord
        s = SktimeStore()
        rec = ModelRecord(model_id="m001",dataset_name="ds",series_name="s",model_name="arima",model_label="A",frequency="M",forecast_horizon=6,timestamps=["t1"],values=[1.0],best_params={},metrics={},finance_metrics={},fitted_at="n",artifact_path="/x",params={})
        with patch.object(s,"_persist_model"):
            s.put_model(rec)
        assert s.get_model("m001").model_name=="arima"

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_overwrite(self, m):
        from backend.services.market_sktime.registry import SktimeStore, ModelRecord
        s = SktimeStore()
        r1 = ModelRecord(model_id="m002",dataset_name="d1",series_name="s1",model_name="ets",model_label="E",frequency="M",forecast_horizon=6,timestamps=["t1"],values=[1.0],best_params={},metrics={},finance_metrics={},fitted_at="n",artifact_path="/x",params={})
        r2 = ModelRecord(model_id="m002",dataset_name="d2",series_name="s2",model_name="theta",model_label="T",frequency="M",forecast_horizon=6,timestamps=["t1"],values=[1.0],best_params={},metrics={},finance_metrics={},fitted_at="l",artifact_path="/y",params={})
        with patch.object(s,"_persist_model"):
            s.put_model(r1); s.put_model(r2)
        assert s.get_model("m002").model_name=="theta"


class TestSktimeStorePredictionCRUD:
    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_get_nonexistent(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        assert SktimeStore().get_prediction("x") is None

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_put_and_get(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        s = SktimeStore()
        with patch.object(s,"_persist_prediction"):
            s.put_prediction("p001",{"row":{"id":"p001","model_id":"m001"},"history":[]})
        assert s.get_prediction("p001")["row"]["model_id"]=="m001"


class TestSktimeStoreVersionCRUD:
    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_get_empty(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        assert SktimeStore().get_versions("r001")==[]

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_add_and_get(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        s = SktimeStore()
        with patch.object(s,"_persist_version"):
            s.add_version("r001",{"version_id":"v1","version_label":"test"})
        vs = s.get_versions("r001")
        assert len(vs)==1 and vs[0]["version_id"]=="v1"

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_update(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        s = SktimeStore()
        with patch.object(s,"_persist_version"):
            s.add_version("r002",{"version_id":"v2","version_label":"orig","adopted":False})
        with patch.object(s,"_persist_version_update"):
            s.update_version("r002","v2",{"version_label":"upd","adopted":True})
        vs = s.get_versions("r002")
        assert vs[0]["version_label"]=="upd" and vs[0]["adopted"] is True

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_update_nonexistent(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        s = SktimeStore()
        with patch.object(s,"_persist_version_update"):
            s.update_version("r003","nx",{"adopted":True})


class TestSktimeStoreBiasReviewCRUD:
    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_get_nonexistent(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        assert SktimeStore().get_bias_review("x") is None

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_put_and_get(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        s = SktimeStore()
        with patch.object(s,"_persist_bias_review"):
            s.put_bias_review("r001",{"review_id":"r001","ape":5.0})
        assert s.get_bias_review("r001")["ape"]==5.0

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_list_by_version_ids(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        s = SktimeStore()
        with patch.object(s,"_persist_bias_review"):
            s.put_bias_review("r001",{"review_id":"r001","version_id":"v1","ape":5.0})
            s.put_bias_review("r002",{"review_id":"r002","version_id":"v2","ape":3.0})
        r = s.list_bias_reviews_by_version_ids({"v1"})
        assert len(r)==1 and r[0]["review_id"]=="r001"

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_update(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        s = SktimeStore()
        with patch.object(s,"_persist_bias_review"):
            s.put_bias_review("r003",{"review_id":"r003","ape":10.0,"notes":"old"})
        with patch.object(s,"_persist_bias_review_update"):
            s.update_bias_review("r003",{"ape":3.0})
        assert s.get_bias_review("r003")["ape"]==3.0


class TestSktimeStoreTemplates:
    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_list_empty(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        assert SktimeStore().list_templates()==[]

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_put(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        s = SktimeStore()
        with patch.object(s,"_persist_template"):
            s.put_template("t001",{"id":"t001","name":"test"})
        assert len(s.list_templates())==1


class TestSktimeStoreImpulseScenarios:
    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_list_empty(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        assert SktimeStore().list_impulse_scenarios()==[]

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_put(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        s = SktimeStore()
        with patch.object(s,"_persist_impulse_scenario"):
            s.put_impulse_scenario("i001",{"id":"i001","name":"shock"})
        assert len(s.list_impulse_scenarios())==1


class TestSktimeStoreProperties:
    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_model_registry(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        assert isinstance(SktimeStore().MODEL_REGISTRY,dict)

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_prediction_registry(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        assert isinstance(SktimeStore().PREDICTION_REGISTRY,dict)

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_version_registry(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        assert isinstance(SktimeStore().VERSION_REGISTRY,dict)

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_bias_review_registry(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        assert isinstance(SktimeStore().BIAS_REVIEW_REGISTRY,dict)

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_template_registry(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        assert isinstance(SktimeStore().TEMPLATE_REGISTRY,dict)

    @patch("backend.services.market_sktime.registry.SktimeStore._load_all_from_db")
    def test_impulse_registry(self, m):
        from backend.services.market_sktime.registry import SktimeStore
        assert isinstance(SktimeStore().IMPULSE_SCENARIO_REGISTRY,dict)


# ============================================================
# 3. SktimeForecastService (forecast.py)
# ============================================================

class TestSktimeForecastServiceTrain:
    @patch("backend.services.sktime_integration.parser.ParamSchemaParser")
    @patch("backend.services.market_sktime.forecast.uuid.uuid4")
    @patch("backend.services.market_sktime.forecast.store")
    @patch("backend.services.market_sktime.forecast.SktimeForecastService._save_artifacts")
    @patch("backend.services.market_sktime.forecast.calculate_finance_metrics")
    @patch("backend.services.market_sktime.forecast.sktime_registry")
    def test_train_basic(self, sk_reg, fin, save, store, uid, Parser):
        mu = MagicMock()
        idx = pd.PeriodIndex(["2023-01","2023-02","2023-03","2023-04","2023-05"],freq="M")
        ss = pd.Series([100.0,110.0,120.0,130.0,140.0],index=idx)
        mu.build_series.return_value = ss
        mu.build_exogenous.return_value = None
        art = MagicMock()
        art.label="ARIMA"; art.best_params={"p":1}; art.metrics={"mape":5.0}
        mod = MagicMock()
        mod.fit.return_value = art
        mod.get_fitted_values.return_value = ss
        mu.series_to_points.return_value=[{"timestamp":"2023-01","value":100.0}]
        sk_reg.get_schema.return_value={"type":"object"}
        sk_reg.build.return_value = mod
        Parser.return_value.parse.return_value={"p":1,"d":1,"q":1}
        fin.return_value={"sharpe":1.5}
        uid.return_value="muid001"

        from backend.services.market_sktime.forecast import SktimeForecastService
        svc = SktimeForecastService(MagicMock(), mu)
        r = svc.train_model(dataset_name="ds",series_name="s",timestamps=["2023-01","2023-02","2023-03","2023-04","2023-05"],values=[100.0,110.0,120.0,130.0,140.0],model_name="arima",frequency="M",forecast_horizon=3,hyperparams={"p":1})
        assert r["model_id"]=="muid001" and "metrics" in r
        assert store.put_model.called


class TestSktimeForecastServicePredict:
    @patch("backend.services.market_sktime.forecast.uuid.uuid4")
    @patch("backend.services.market_sktime.forecast.SktimeForecastService._load_artifacts")
    @patch("backend.services.market_sktime.forecast.store")
    @patch("backend.services.market_sktime.forecast.sktime_registry")
    def test_predict_basic(self, sk_reg, store, la, uid):
        mu = MagicMock()
        rec = MagicMock()
        rec.timestamps=["2023-01","2023-02","2023-03"]
        rec.values=[100.0,110.0,120.0]; rec.frequency="M"; rec.model_name="arima"
        rec.dataset_name="ds"; rec.series_name="s"; rec.model_label="ARIMA"
        rec.artifact_path="/tmp/m.pkl"; rec.params={}
        idx = pd.PeriodIndex(["2023-01","2023-02","2023-03"],freq="M")
        mu.build_series.return_value = pd.Series([100.0,110.0,120.0],index=idx)
        mu.build_future_exogenous.return_value = None
        fcast = pd.Series([130.0,140.0],index=pd.PeriodIndex(["2023-04","2023-05"],freq="M"))
        mod = MagicMock()
        mod.predict.return_value = fcast
        mod.predict_interval.return_value = pd.DataFrame({"lower":[125.0,135.0],"upper":[135.0,145.0]})
        mu.series_to_points.side_effect = [[{"timestamp":"2023-01","value":100.0}],[{"timestamp":"2023-04","value":130.0},{"timestamp":"2023-05","value":140.0}]]
        mu.interval_to_points.return_value = [{"timestamp":"2023-04","lower":125.0,"upper":135.0}]
        sk_reg.build.return_value = mod
        la.return_value = MagicMock()
        uid.return_value = "puuid001"

        from backend.services.market_sktime.forecast import SktimeForecastService
        svc = SktimeForecastService(MagicMock(), mu)
        with patch.dict("backend.services.market_sktime.registry.MODEL_REGISTRY",{"model-001":rec}):
            r = svc.predict("model-001",2)
        assert r["prediction_id"]=="puuid001" and r["horizon"]==2
        assert store.put_prediction.called

    def test_predict_not_found(self):
        mu = MagicMock()
        from backend.services.market_sktime.forecast import SktimeForecastService
        svc = SktimeForecastService(MagicMock(), mu)
        with patch.dict("backend.services.market_sktime.registry.MODEL_REGISTRY",{}):
            with pytest.raises(ValueError, match="不存在"):
                svc.predict("nx",3)


class TestSktimeForecastServiceLoadArtifacts:
    def test_path_outside_dir(self, tmp_path):
        from backend.services.market_sktime.forecast import SktimeForecastService
        svc = SktimeForecastService(MagicMock(),MagicMock())
        with pytest.raises(ValueError, match="禁止"):
            svc._load_artifacts(str(tmp_path/"outside.pkl"))

    def test_file_not_found(self):
        from backend.services.market_sktime.forecast import SktimeForecastService, ARTIFACT_DIR
        svc = SktimeForecastService(MagicMock(),MagicMock())
        with pytest.raises(FileNotFoundError, match="不存在"):
            svc._load_artifacts(str(ARTIFACT_DIR/"nx.pkl"))


class TestSktimeForecastServiceBuildForecastInterval:
    def test_no_points(self):
        from backend.services.market_sktime.forecast import SktimeForecastService
        assert SktimeForecastService(MagicMock(),MagicMock()).build_forecast_interval_payload({}) is None

    def test_basic(self):
        from backend.services.market_sktime.forecast import SktimeForecastService
        svc = SktimeForecastService(MagicMock(),MagicMock())
        p = {"prediction_points":[{"timestamp":"2023-06","value":150.0}],"confidence_interval":[{"timestamp":"2023-06","lower":140.0,"upper":160.0}]}
        r = svc.build_forecast_interval_payload(p)
        assert r is not None and r["point_forecast"]==150.0

    def test_no_intervals(self):
        from backend.services.market_sktime.forecast import SktimeForecastService
        svc = SktimeForecastService(MagicMock(),MagicMock())
        p = {"prediction_points":[{"timestamp":"2023-06","value":150.0}],"confidence_interval":[]}
        r = svc.build_forecast_interval_payload(p)
        assert r is not None and r["interval_width"]==0.0

    def test_low_uncertainty(self):
        from backend.services.market_sktime.forecast import SktimeForecastService
        svc = SktimeForecastService(MagicMock(),MagicMock())
        p = {"prediction_points":[{"timestamp":"2023-06","value":150.0}],"confidence_interval":[{"timestamp":"2023-06","lower":149.0,"upper":151.0}]}
        assert svc.build_forecast_interval_payload(p)["uncertainty_level"]=="low"


class TestSktimeForecastServiceBuildDefaultScenarios:
    def test_basic(self):
        from backend.services.market_sktime.forecast import SktimeForecastService
        svc = SktimeForecastService(MagicMock(),MagicMock())
        p = {"prediction_points":[{"timestamp":"2023-06","value":150.0}]}
        sc = svc.build_default_scenarios(p)
        assert len(sc)==3 and sc[0]["scenario_id"]=="baseline"

    def test_no_points(self):
        from backend.services.market_sktime.forecast import SktimeForecastService
        svc = SktimeForecastService(MagicMock(),MagicMock())
        sc = svc.build_default_scenarios({"prediction_points":[]})
        assert len(sc)==3 and sc[0]["result"]["point_forecast"]==0.0
"""

with open(path, "a", encoding="utf-8") as f:
    f.write(part2)

with open(path, encoding="utf-8") as _f:
    lines = _f.read().splitlines()
print(f"Part 2 appended. Total lines: {len(lines)}")
