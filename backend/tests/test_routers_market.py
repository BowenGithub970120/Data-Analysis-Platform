"""
routers/market 测试文件
========================
测试 market 目录下需要覆盖的 routers:
- market_insight_router.py
- beeftochina_data_router.py
"""

from io import BytesIO
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

# ── 测试夹具 ──────────────────────────────────────────────────────────────────


@pytest.fixture
def mock_user():
    # 2026-12-30：market_insight 写端点已挂 @require_perm*，新权限码按 owner 决策
    # 只对 R_SUPER 放行 → 测试身份需带 role_code=R_SUPER（保留原 role 字段）。
    return {"sub": "test-user-123", "email": "test@example.com", "role": "user", "role_code": "R_SUPER"}


# ── market_insight_router 测试 ───────────────────────────────────────────────


class TestMarketInsightRouter:
    """测试 market_insight_router 端点 - 使用 mock service"""

    @pytest.fixture
    def mi_app(self, mock_user):
        from backend.src.apps.market_insight.api.routers.market_insight_router import get_market_insight_service
        from backend.src.apps.market_insight.api.routers.market_insight_router import router as mi_router
        from backend.src.shared.core.auth import get_current_user

        mock_service = MagicMock()
        mock_service.sync_excel_to_sqlite.return_value = {
            "sheets": ["Sheet1"],
            "rows_imported": 100,
        }
        mock_service.analyze_excel_structure.return_value = {
            "sheet_name": "Sheet1",
            "row_count": 100,
            "header_row_index": 0,
            "columns": ["Date", "Price", "Volume"],
            "segments": [],
        }
        mock_service.get_source_config.return_value = {"excel_path": "/tmp/test.xlsx"}
        mock_service.get_source_config_public.return_value = {"last_synced_at": "2024-01-01T10:00:00"}
        mock_service.get_history_table.return_value = {
            "data": [{"date": "2024-01-01", "import_value": 1000, "export_value": 800}],
            "total": 1,
            "page": 1,
            "page_size": 20,
        }
        mock_service.save_forecast_version.return_value = {
            "id": "version-1",
            "version": {"forecast": "data"},
        }
        mock_service.delete_forecast_version.return_value = {"message": "Deleted"}
        mock_service.get_runtime_config.return_value = {
            "horizon": 1,
            "model_mode": "auto",
        }
        mock_service.set_runtime_config.return_value = {"message": "Saved"}
        mock_service.calculate.return_value = {
            "forecast": [{"month": "2024-02", "value": 1000}],
            "metrics": {"mape": 0.05},
        }
        mock_service.get_available_indicators.return_value = {"indicators": ["pca", "famd", "correlation"]}
        mock_service.calculate_factor_analysis.return_value = {
            "method": "pca",
            "components": [{"pc1": 0.5, "pc2": 0.3}],
        }
        mock_service.diagnose_factor_data.return_value = {
            "variables": ["var1", "var2"],
            "missing_rate": 0.02,
            "valid_rows": 98,
        }

        async def mock_get_service():
            return mock_service

        app = FastAPI()
        app.include_router(mi_router)

        # 2026-12-30：@require_perm_async 通过 _resolve_user_arg 的 fallback 从
        # request.state.current_user 取用户；仅 return 而不写 state 会让权限判定拿到
        # None → 403。market_insight 写端点已挂权限装饰器，故这里必须写 state。
        async def fake_user(request: Request):
            request.state.current_user = mock_user
            return mock_user

        app.dependency_overrides[get_current_user] = fake_user
        app.dependency_overrides[get_market_insight_service] = mock_get_service
        return TestClient(app)

    def test_upload_source_invalid_format(self, mi_app):
        """测试上传不支持的文件格式"""
        file_content = b"not an excel file"
        response = mi_app.post(
            "/api/market-insight/upload-source",
            files={"file": ("test.txt", BytesIO(file_content), "text/plain")},
        )
        assert response.status_code == 400
        assert "仅支持上传 Excel 文件" in response.json()["detail"]

    def test_get_source_config(self, mi_app):
        """测试获取数据源配置"""
        response = mi_app.get("/api/market-insight/source-config")
        assert response.status_code == 200
        assert "data" in response.json()

    def test_get_runtime_config(self, mi_app):
        """测试获取运行配置"""
        response = mi_app.get("/api/market-insight/runtime-config")
        assert response.status_code == 200

    def test_get_report(self, mi_app):
        """测试获取行情报告"""
        response = mi_app.get("/api/market-insight/report")
        assert response.status_code == 200

    def test_get_factor_indicators(self, mi_app):
        """测试获取因子指标列表"""
        response = mi_app.get("/api/market-insight/factor-indicators")
        assert response.status_code == 200

    def test_get_factor_analysis_pca(self, mi_app):
        """测试 PCA 因子分析"""
        response = mi_app.get("/api/market-insight/factor-analysis?method=pca&variables=import_value,export_value")
        assert response.status_code == 200

    def test_get_factor_analysis_famd(self, mi_app):
        """测试 FAMD 因子分析"""
        response = mi_app.get("/api/market-insight/factor-analysis?method=famd&variables=import_value")
        assert response.status_code == 200

    def test_get_factor_data_quality(self, mi_app):
        """测试数据质量诊断"""
        response = mi_app.get("/api/market-insight/factor-data-quality?variables=import_value,export_value")
        assert response.status_code == 200
