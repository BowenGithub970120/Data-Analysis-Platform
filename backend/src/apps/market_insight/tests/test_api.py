"""market_insight API 冒烟测试

覆盖 backend/src/apps/market_insight/api/routers/market_insight_router.py 中的：
  - Pydantic 请求模型
  - _transform_sheet_analysis 辅助函数
  - API 端点冒烟测试（mock 依赖，不连接真实数据库）
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.src.apps.market_insight.api.routers.market_insight_router import (
    SaveForecastVersionPayload,
    SaveRuntimeConfigPayload,
    UpdateTargetConfigPayload,
    UserStateRequest,
    _transform_sheet_analysis,
    router,
)
from backend.src.apps.market_insight.application.service import (
    get_market_insight_service,
)
from backend.src.shared.core.auth import get_current_user

# ── Pydantic 请求模型测试 ────────────────────────────────────────────────────


class TestRequestModels:
    """路由中定义的 Pydantic 请求模型测试"""

    def test_save_forecast_version_payload(self):
        payload = SaveForecastVersionPayload(version={"id": "v1", "label": "test"})
        assert payload.version == {"id": "v1", "label": "test"}

    def test_save_forecast_version_payload_empty(self):
        payload = SaveForecastVersionPayload(version={})
        assert payload.version == {}

    def test_save_runtime_config_payload(self):
        payload = SaveRuntimeConfigPayload(runtime_config={"min_train_size": 12})
        assert payload.runtime_config["min_train_size"] == 12

    def test_update_target_config_payload(self):
        payload = UpdateTargetConfigPayload(target_col="total_import", target_label="总计")
        assert payload.target_col == "total_import"
        assert payload.target_label == "总计"

    def test_user_state_request_default(self):
        payload = UserStateRequest()
        assert payload.state == {}

    def test_user_state_request_with_data(self):
        payload = UserStateRequest(state={"key": "value"})
        assert payload.state == {"key": "value"}


# ── _transform_sheet_analysis 辅助函数测试 ────────────────────────────────────


class TestTransformSheetAnalysis:
    """_transform_sheet_analysis 辅助函数测试"""

    @pytest.fixture
    def mock_service(self):
        return MagicMock()

    def test_calculates_data_row_count(self, mock_service):
        """有 row_count 和 header_row_index 时应计算 data_row_count。"""
        analysis = {
            "row_count": 100,
            "header_row_index": 2,
            "sheet_name": "Sheet1",
            "segments": [],
        }
        result = _transform_sheet_analysis(analysis, mock_service)
        assert result["data_row_count"] == 97  # 100 - 2 - 1

    def test_missing_row_count_defaults_to_zero(self, mock_service):
        """缺少 row_count 时 data_row_count 应为 0。"""
        analysis = {"sheet_name": "Sheet1", "segments": []}
        result = _transform_sheet_analysis(analysis, mock_service)
        assert result["data_row_count"] == 0

    def test_error_returns_early(self, mock_service):
        """有 error 字段时应提前返回。"""
        analysis = {"error": "parse failed", "sheet_name": "", "segments": None}
        result = _transform_sheet_analysis(analysis, mock_service)
        assert result["error"] == "parse failed"
        assert result["data_row_count"] == 0

    def test_no_sheet_name_returns_early(self, mock_service):
        """无 sheet_name 时应提前返回。"""
        analysis = {"row_count": 50, "header_row_index": 1, "sheet_name": "", "segments": None}
        result = _transform_sheet_analysis(analysis, mock_service)
        assert result["data_row_count"] == 48
        assert result["date_range"] == ""

    def test_segments_none_becomes_empty_list(self, mock_service):
        """segments 为 None 且无 error 时应变为空列表。"""
        analysis = {
            "row_count": 10,
            "header_row_index": 0,
            "sheet_name": "Sheet1",
            "segments": None,
        }
        # 需要 Path.exists 返回 True 才能跳过提前返回，
        # 然后让 pd.read_excel 抛异常使控制流到达 segments 转换逻辑
        with (
            patch("backend.src.apps.market_insight.api.routers.market_insight_router.Path") as mock_path,
            patch(
                "backend.src.apps.market_insight.api.routers.market_insight_router.pd.read_excel",
                side_effect=Exception("mock error"),
            ),
        ):
            mock_path.return_value.exists.return_value = True
            result = _transform_sheet_analysis(analysis, mock_service, excel_path="/mock/path.xlsx")
        assert result["segments"] == []

    def test_negative_data_row_count_clamped_to_zero(self, mock_service):
        """data_row_count 为负数时应被 clamp 到 0。"""
        analysis = {
            "row_count": 2,
            "header_row_index": 5,
            "sheet_name": "Sheet1",
            "segments": [],
        }
        result = _transform_sheet_analysis(analysis, mock_service)
        assert result["data_row_count"] == 0


# ── API 端点冒烟测试 ─────────────────────────────────────────────────────────


@pytest.fixture
def mock_market_insight_service():
    """Mock MarketInsightService 实例。"""
    service = MagicMock()
    service.get_runtime_config.return_value = {"min_train_size": 12}
    service.get_source_config.return_value = {"data_source_mode": "preset", "excel_path": ""}
    service.get_source_config_public.return_value = {
        "data_source_mode": "preset",
        "last_synced_at": None,
        "uploaded_filename": None,
        "tables": [],
    }
    service.get_available_columns.return_value = []
    service.get_feature_column_schema.return_value = {}
    service.get_training_feature_plan.return_value = {}
    service.get_available_indicators.return_value = []
    service.get_model_results.return_value = []
    service.get_training_progress.return_value = {"new_count": 0}
    return service


@pytest.fixture
def mock_user():
    """Mock 认证用户。"""
    return {"sub": "test-user-id", "email": "test@example.com", "role": "authenticated"}


@pytest.fixture
def client(mock_market_insight_service, mock_user):
    """创建测试客户端，覆盖认证和服务依赖。"""
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: mock_user
    app.dependency_overrides[get_market_insight_service] = lambda: mock_market_insight_service
    return TestClient(app)


class TestAPIEndpoints:
    """API 端点冒烟测试"""

    def test_get_runtime_config(self, client, mock_market_insight_service):
        """GET /runtime-config 应返回运行时配置。"""
        response = client.get("/api/v1/market-insight/runtime-config")
        assert response.status_code == 200
        data = response.json()["data"]
        assert data == {"min_train_size": 12}
        mock_market_insight_service.get_runtime_config.assert_called_once()

    def test_get_source_config(self, client):
        """GET /source-config 应返回数据源配置。"""
        response = client.get("/api/v1/market-insight/source-config")
        assert response.status_code == 200
        data = response.json()["data"]
        assert "data_source_mode" in data

    def test_get_available_columns(self, client):
        """GET /available-columns 应返回可用列列表。"""
        response = client.get("/api/v1/market-insight/available-columns")
        assert response.status_code == 200
        assert response.json()["data"] == []

    def test_get_feature_column_schema(self, client):
        """GET /feature-column-schema 应返回 schema。"""
        response = client.get("/api/v1/market-insight/feature-column-schema")
        assert response.status_code == 200
        assert response.json()["data"] == {}

    def test_get_training_feature_plan(self, client):
        """GET /training-feature-plan 应返回训练特征计划。"""
        response = client.get("/api/v1/market-insight/training-feature-plan")
        assert response.status_code == 200
        assert response.json()["data"] == {}

    def test_get_factor_indicators(self, client):
        """GET /factor-indicators 应返回指标列表。"""
        response = client.get("/api/v1/market-insight/factor-indicators")
        assert response.status_code == 200
        assert response.json()["data"] == []

    def test_get_model_results(self, client):
        """GET /model-results 应返回模型结果。"""
        response = client.get("/api/v1/market-insight/model-results")
        assert response.status_code == 200
        assert response.json()["data"] == []

    def test_get_training_progress(self, client):
        """GET /training-progress 应返回训练进度。"""
        response = client.get("/api/v1/market-insight/training-progress")
        assert response.status_code == 200
        data = response.json()["data"]
        assert "new_count" in data

    def test_save_runtime_config(self, client, mock_market_insight_service):
        """POST /runtime-config 应保存运行时配置。"""
        mock_market_insight_service.set_runtime_config.return_value = {"min_train_size": 24}
        response = client.post(
            "/api/v1/market-insight/runtime-config",
            json={"runtime_config": {"min_train_size": 24}},
        )
        assert response.status_code == 200
        assert response.json()["data"]["min_train_size"] == 24

    def test_update_target_config(self, client, mock_market_insight_service):
        """POST /source-config 应更新目标列配置。"""
        mock_market_insight_service.update_target_config.return_value = {
            "target_col": "total_import",
            "target_label": "总计",
        }
        response = client.post(
            "/api/v1/market-insight/source-config",
            json={"target_col": "total_import", "target_label": "总计"},
        )
        assert response.status_code == 200

    def test_get_training_status(self, client):
        """GET /training-status 应返回训练状态。"""
        response = client.get("/api/v1/market-insight/training-status")
        assert response.status_code == 200
        data = response.json()["data"]
        assert "active" in data
        assert data["active"] is False

    def test_clear_training_status(self, client):
        """POST /training-status/clear 应清理训练锁。"""
        response = client.post("/api/v1/market-insight/training-status/clear")
        assert response.status_code == 200
        assert response.json()["data"]["cleared"] is True

    def test_get_user_state(self, client):
        """GET /user-state 应返回用户状态。"""
        response = client.get("/api/v1/market-insight/user-state")
        assert response.status_code == 200
        assert "data" in response.json()

    def test_save_user_state(self, client):
        """POST /user-state 应保存用户状态。"""
        response = client.post(
            "/api/v1/market-insight/user-state",
            json={"state": {"key": "value"}},
        )
        assert response.status_code == 200
        assert response.json()["data"]["saved"] is True

    def test_clear_user_state(self, client):
        """DELETE /user-state 应清除用户状态。"""
        response = client.delete("/api/v1/market-insight/user-state")
        assert response.status_code == 200
        assert response.json()["ok"] is True

    def test_save_forecast_version(self, client, mock_market_insight_service):
        """POST /forecast-versions 应保存预测版本。"""
        mock_market_insight_service.save_forecast_version.return_value = {"saved_version": {}}
        response = client.post(
            "/api/v1/market-insight/forecast-versions",
            json={"version": {"version_id": "v1"}},
        )
        assert response.status_code == 200

    def test_get_history_table_value_error(self, client, mock_market_insight_service):
        """GET /history-table 服务层抛 ValueError 时应返回 400。"""
        mock_market_insight_service.get_history_table.side_effect = ValueError("invalid page")
        response = client.get("/api/v1/market-insight/history-table")
        assert response.status_code == 400
        assert "invalid page" in response.json()["detail"]

    def test_get_history_table_file_not_found(self, client, mock_market_insight_service):
        """GET /history-table 服务层抛 FileNotFoundError 时应返回 404。"""
        mock_market_insight_service.get_history_table.side_effect = FileNotFoundError("no data")
        response = client.get("/api/v1/market-insight/history-table")
        assert response.status_code == 404
