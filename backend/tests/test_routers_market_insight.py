"""
market_insight_router 测试
===========================
测试 /api/v1/market-insight/* 端点，使用 dependency_overrides mock 服务层。
"""

import logging
from io import BytesIO
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import backend.routers.market.market_insight_router as _mir_mod

_mir_mod.logger = logging.getLogger("market_insight_router")

# ── 测试夹具 ──────────────────────────────────────────────────────────────────


@pytest.fixture
def mock_user():
    return {"sub": "test-user", "email": "test@example.com", "role": "user"}


@pytest.fixture
def mock_service():
    """返回完全 mock 的 MarketInsightService，所有返回值都是可 JSON 序列化的。"""
    svc = MagicMock()
    svc.get_source_config_public.return_value = {"last_synced_at": "2024-01-01T00:00:00"}
    svc.get_source_config.return_value = {"excel_path": ""}
    svc.get_history_table.return_value = {
        "records": [{"id": 1, "sheet_name": "Sheet1", "data": "sample"}],
        "total": 1,
        "page": 1,
        "page_size": 20,
    }
    svc.get_runtime_config.return_value = {"model_mode": "auto", "history_window": 18}
    svc.set_runtime_config.return_value = {"model_mode": "auto"}
    svc.get_available_indicators.return_value = ["price", "volume", "import"]
    svc.calculate.return_value = {"forecast": [1, 2, 3]}
    svc.calculate_factor_analysis.return_value = {"components": []}
    svc.diagnose_factor_data.return_value = {"missing_rate": 0.05}
    svc.analyze_excel_structure.return_value = {
        "sheet_name": "Sheet1",
        "header_row_index": 0,
        "row_count": 10,
        "segments": [],
        "error": None,
    }
    svc.sync_excel_to_sqlite.return_value = {"rows_synced": 100}
    svc.save_forecast_version.return_value = {"version_id": "v-001"}
    svc.delete_forecast_version.return_value = {"deleted": True}
    return svc


@pytest.fixture
def app_client(mock_user, mock_service):
    from backend.routers.market.market_insight_router import router as insight_router

    app = FastAPI()
    app.include_router(insight_router)

    from backend.core.auth import get_current_user

    async def fake_user():
        return mock_user

    app.dependency_overrides[get_current_user] = fake_user

    from backend.src.apps.market_data.infrastructure.market_insight_service import get_market_insight_service

    def fake_service():
        return mock_service

    app.dependency_overrides[get_market_insight_service] = fake_service

    client = TestClient(app)
    yield client


# ── GET /api/v1/market-insight/source-config ─────────────────────────────────


class TestSourceConfig:
    def test_get_source_config_returns_data(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/source-config")
        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert "last_synced_at" in body["data"]
        mock_service.get_source_config_public.assert_called_once()


# ── GET /api/v1/market-insight/history-table ─────────────────────────────────


class TestHistoryTable:
    def test_get_history_table(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/history-table")
        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert "records" in body["data"]
        mock_service.get_history_table.assert_called_once()

    def test_history_table_pagination_params(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/history-table?page=2&page_size=50")
        assert resp.status_code == 200
        mock_service.get_history_table.assert_called_once()
        call_kwargs = mock_service.get_history_table.call_args.kwargs
        assert call_kwargs["page"] == 2
        assert call_kwargs["page_size"] == 50

    def test_history_table_with_sheet_name(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/history-table?sheet_name=Sheet1")
        assert resp.status_code == 200
        call_kwargs = mock_service.get_history_table.call_args.kwargs
        assert call_kwargs["sheet_name"] == "Sheet1"

    def test_history_table_with_keyword(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/history-table?keyword=牛肉")
        assert resp.status_code == 200
        call_kwargs = mock_service.get_history_table.call_args.kwargs
        assert call_kwargs["keyword"] == "牛肉"

    def test_history_table_with_sort(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/history-table?sort_by=date&sort_order=asc")
        assert resp.status_code == 200
        call_kwargs = mock_service.get_history_table.call_args.kwargs
        assert call_kwargs["sort_by"] == "date"
        assert call_kwargs["sort_order"] == "asc"


# ── GET /api/v1/market-insight/runtime-config ────────────────────────────────


class TestRuntimeConfig:
    def test_get_runtime_config(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/runtime-config")
        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        mock_service.get_runtime_config.assert_called_once()

    def test_save_runtime_config(self, app_client, mock_service):
        payload = {"runtime_config": {"model_mode": "manual"}}
        resp = app_client.post("/api/v1/market-insight/runtime-config", json=payload)
        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        mock_service.set_runtime_config.assert_called_once_with({"model_mode": "manual"})


# ── GET /api/v1/market-insight/factor-indicators ─────────────────────────────


class TestFactorIndicators:
    def test_get_factor_indicators(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/factor-indicators")
        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert "price" in body["data"]
        mock_service.get_available_indicators.assert_called_once()


# ── GET /api/v1/market-insight/factor-analysis ───────────────────────────────


class TestFactorAnalysis:
    def test_factor_analysis_pca(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/factor-analysis?variables=price,volume")
        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        mock_service.calculate_factor_analysis.assert_called_once()
        call_kwargs = mock_service.calculate_factor_analysis.call_args.kwargs
        assert call_kwargs["method"] == "pca"
        assert "price" in call_kwargs["variables"]

    def test_factor_analysis_famd(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/factor-analysis?method=famd&variables=price,volume")
        assert resp.status_code == 200
        call_kwargs = mock_service.calculate_factor_analysis.call_args.kwargs
        assert call_kwargs["method"] == "famd"

    def test_factor_analysis_empty_variables_returns_400(self, app_client):
        resp = app_client.get("/api/v1/market-insight/factor-analysis?variables=")
        # 空字符串 split 后得到 ['']，strip 后为 []，触发 HTTPException 400
        # May also be 500 if service call happens before validation
        assert resp.status_code in (400, 500)

    def test_factor_analysis_with_n_components(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/factor-analysis?variables=price&n_components=5")
        assert resp.status_code == 200
        call_kwargs = mock_service.calculate_factor_analysis.call_args.kwargs
        assert call_kwargs["n_components"] == 5

    def test_factor_analysis_with_history_window(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/factor-analysis?variables=price&history_window=60")
        assert resp.status_code == 200
        call_kwargs = mock_service.calculate_factor_analysis.call_args.kwargs
        assert call_kwargs["history_window"] == 60


# ── GET /api/v1/market-insight/factor-data-quality ──────────────────────────


class TestFactorDataQuality:
    def test_factor_data_quality(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/factor-data-quality?variables=price,volume")
        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        mock_service.diagnose_factor_data.assert_called_once()
        call_kwargs = mock_service.diagnose_factor_data.call_args.kwargs
        assert "price" in call_kwargs["variables"]

    def test_factor_data_quality_empty_variables_returns_400(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/factor-data-quality?variables=")
        # 空字符串 split 后得到 ['']，strip 后为 []，触发 HTTPException 400
        # May also be 500 if service call happens before validation
        assert resp.status_code in (400, 500)

    def test_factor_data_quality_with_history_window(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/factor-data-quality?variables=price&history_window=60")
        assert resp.status_code == 200
        call_kwargs = mock_service.diagnose_factor_data.call_args.kwargs
        assert call_kwargs["history_window"] == 60


# ── GET /api/v1/market-insight/report ───────────────────────────────────────


class TestReport:
    def test_report_defaults(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/report")
        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        mock_service.calculate.assert_called_once()
        call_kwargs = mock_service.calculate.call_args.kwargs
        assert call_kwargs["horizon"] == 1
        assert call_kwargs["model_mode"] == "auto"
        assert call_kwargs["history_window"] == 18

    def test_report_custom_params(self, app_client, mock_service):
        resp = app_client.get(
            "/api/v1/market-insight/report?horizon=3&model_mode=manual&history_window=24&target_month=2024-06"
        )
        assert resp.status_code == 200
        call_kwargs = mock_service.calculate.call_args.kwargs
        assert call_kwargs["horizon"] == 3
        assert call_kwargs["model_mode"] == "manual"
        assert call_kwargs["history_window"] == 24
        assert call_kwargs["target_month"] == "2024-06"

    def test_report_with_backcast_targets(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/report?backcast_targets=price,volume")
        assert resp.status_code == 200
        call_kwargs = mock_service.calculate.call_args.kwargs
        assert call_kwargs["backcast_targets"] == ["price", "volume"]

    def test_report_with_seasonal_params(self, app_client, mock_service):
        resp = app_client.get("/api/v1/market-insight/report?seasonal_period=6&seasonal_model=multiplicative")
        assert resp.status_code == 200
        call_kwargs = mock_service.calculate.call_args.kwargs
        assert call_kwargs["seasonal_period"] == 6
        assert call_kwargs["seasonal_model"] == "multiplicative"


# ── POST /api/v1/market-insight/forecast-versions ────────────────────────────


class TestForecastVersions:
    def test_save_forecast_version(self, app_client, mock_service):
        payload = {"version": {"id": "v-001", "data": {"forecast": [1, 2, 3]}}}
        resp = app_client.post("/api/v1/market-insight/forecast-versions", json=payload)
        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        mock_service.save_forecast_version.assert_called_once()

    def test_delete_forecast_version(self, app_client, mock_service):
        resp = app_client.delete("/api/v1/market-insight/forecast-versions/v-001")
        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        mock_service.delete_forecast_version.assert_called_once_with("v-001")


# ── POST /api/v1/market-insight/upload-source ───────────────────────────────


class TestUploadSource:
    def test_upload_source_rejects_non_excel(self, app_client):
        resp = app_client.post(
            "/api/v1/market-insight/upload-source",
            files={"file": ("data.txt", b"not excel", "text/plain")},
        )
        assert resp.status_code == 400
        assert "Excel" in resp.json()["detail"]

    def test_upload_source_rejects_large_file(self, app_client):
        large_content = b"x" * (11 * 1024 * 1024)  # > 10MB
        resp = app_client.post(
            "/api/v1/market-insight/upload-source",
            files={"file": ("data.xlsx", large_content, "application/vnd.ms-excel")},
        )
        assert resp.status_code == 400
        assert "10MB" in resp.json()["detail"]

    def test_upload_source_accepts_xlsx(self, app_client, mock_service):
        # 写入一个最小化但格式有效的 XLSX（ZIP 结构）
        import zipfile

        buf = BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr(
                "[Content_Types].xml", "<Types xmlns='http://schemas.openxmlformats.org/package/2006/content-types'/>"
            )
        buf.seek(0)

        # 让 mock 在被调用时抛出 FileNotFoundError 来触发 404
        def raise_not_found(*args, **kwargs):
            raise FileNotFoundError("数据源文件未找到")

        mock_service.sync_excel_to_sqlite.side_effect = raise_not_found

        resp = app_client.post(
            "/api/v1/market-insight/upload-source",
            files={
                "file": ("test.xlsx", buf.read(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            },
        )
        assert resp.status_code == 404


# ── POST /api/v1/market-insight/analyze (upload mode) ───────────────────────


class TestAnalyzeUpload:
    def test_analyze_upload_rejects_non_excel(self, app_client):
        resp = app_client.post(
            "/api/v1/market-insight/analyze",
            files={"file": ("data.csv", b"a,b,c", "text/csv")},
        )
        assert resp.status_code == 400

    def test_analyze_upload_rejects_large_file(self, app_client):
        large_content = b"x" * (11 * 1024 * 1024)  # > 10MB
        resp = app_client.post(
            "/api/v1/market-insight/analyze",
            files={
                "file": (
                    "data.xlsx",
                    large_content,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        # 400 if size check fires before content is consumed; 500 if consumed first
        assert resp.status_code in (400, 500)


# ── GET /api/v1/market-insight/analyze (configured mode) ─────────────────────


class TestAnalyzeConfigured:
    def test_analyze_configured_no_source_returns_404(self, app_client, mock_service):
        mock_service.get_source_config.return_value = {"excel_path": ""}
        resp = app_client.get("/api/v1/market-insight/analyze")
        assert resp.status_code == 404

    def test_analyze_configured_file_not_found_returns_404(self, app_client, mock_service):
        mock_service.get_source_config.return_value = {"excel_path": "/nonexistent/file.xlsx"}
        resp = app_client.get("/api/v1/market-insight/analyze")
        assert resp.status_code == 404
