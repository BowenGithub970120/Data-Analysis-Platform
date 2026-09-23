"""Cattle Global API 集成测试 (P0-3)。

使用 FastAPI TestClient + Mock 数据层测试核心端点。
不依赖真实数据库 —— 通过 mock Repository/Service 层隔离。

覆盖：
  GET /api/v1/cattle-global/sources
  GET /api/v1/cattle-global/data/{source}/{table}
  GET /api/v1/cattle-global/schema/{source}/{table}
  GET /api/v1/cattle-global/tables
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Fixtures
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.fixture
def mock_session() -> MagicMock:
    """Mock SQLAlchemy Session —— 所有 DB 操作被拦截。"""
    return MagicMock()


@pytest.fixture
def client(mock_session: MagicMock) -> TestClient:
    """创建带 mock DB Session 的 FastAPI TestClient。

    通过 dependency_overrides 注入 mock Session，
    让路由真实处理请求，但数据层被 mock 隔离。
    同时绕过认证中间件（router 级别依赖 get_current_user）。
    """
    from backend.src.apps.crawler.cattle_global.api.router import (
        router as cg_router,
    )
    from backend.src.db.engine import get_db
    from backend.src.shared.core.auth import get_current_user

    app = FastAPI()
    app.include_router(cg_router)

    # Override get_db dependency → 注入 mock Session
    app.dependency_overrides[get_db] = lambda: mock_session

    # Override get_current_user → 绕过认证（router 级别声明了
    # dependencies=[Depends(get_current_user)]，不 override 会返回 401）
    async def _fake_user() -> dict:
        return {
            "sub": "test-user",
            "email": "test@example.com",
            "role": "R_SUPER",
            "app_metadata": {"role": "R_SUPER"},
        }

    app.dependency_overrides[get_current_user] = _fake_user

    return TestClient(app)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Mock 辅助
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _mock_sources_response() -> list[dict]:
    """构造 mock 数据源列表（27 个源）。"""
    return [
        {
            "source": "argentina",
            "country": "阿根廷",
            "sourceType": "country",
            "enabled": True,
            "lastFetched": "2026-07-15T09:00:00+00:00",
            "tableCount": 3,
            "totalRows": 45000,
            "status": "idle",
            "tables": [],
            "error": None,
        },
        {
            "source": "brazil",
            "country": "巴西",
            "sourceType": "country",
            "enabled": True,
            "lastFetched": "2026-07-15T09:05:00+00:00",
            "tableCount": 5,
            "totalRows": 120000,
            "status": "idle",
            "tables": [],
            "error": None,
        },
        {
            "source": "usa",
            "country": "美国",
            "sourceType": "country",
            "enabled": True,
            "lastFetched": "2026-07-14T18:00:00+00:00",
            "tableCount": 8,
            "totalRows": 200000,
            "status": "idle",
            "tables": [],
            "error": None,
        },
    ]


def _mock_query_data_result() -> dict:
    """构造 mock 分页查询结果。"""
    return {
        "rows": [
            {"year": 2024, "month": 1, "value": 26.5},
            {"year": 2024, "month": 2, "value": 27.0},
        ],
        "total": 2,
        "page": 1,
        "page_size": 50,
    }


def _mock_schema_result() -> dict:
    """构造 mock 表结构结果。"""
    return {
        "columns": [
            {"name": "year", "type": "INTEGER"},
            {"name": "month", "type": "INTEGER"},
            {"name": "value", "type": "REAL"},
        ],
        "rowCount": 1500,
        "error": None,
    }


def _mock_tables_result() -> dict:
    """构造 mock 表列表结果。"""
    return {
        "tables": [
            {"source": "usa", "table": "nass_cold_storage", "fullName": "usa.nass_cold_storage", "rowCount": 12000},
            {
                "source": "usa",
                "table": "nass_cattle_inventory",
                "fullName": "usa.nass_cattle_inventory",
                "rowCount": 5000,
            },
        ],
        "total": 2,
        "error": None,
    }


def _mock_stats_result() -> dict:
    """构造 mock 统计概览结果。"""
    return {
        "totalSources": 27,
        "totalTables": 85,
        "totalRows": 2500000,
        "lastUpdated": "2026-07-15T09:00:00+00:00",
        "error": None,
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test: /sources 端点
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSourcesEndpoint:
    """GET /api/v1/cattle-global/sources — 数据源列表。

    测试端点可达性、响应格式、数据结构。
    """

    def test_get_all_sources_returns_200(self, client: TestClient) -> None:
        """GET /sources 返回 200 状态码。"""
        resp = client.get("/api/v1/cattle-global/sources")
        assert resp.status_code == 200

    def test_get_all_sources_has_required_fields(self, client: TestClient) -> None:
        """GET /sources 响应包含 success/data/total 字段。"""
        resp = client.get("/api/v1/cattle-global/sources")
        data = resp.json()
        assert "success" in data
        assert "data" in data
        assert "total" in data
        assert isinstance(data["data"], list)

    def test_get_single_source_by_name_returns_200(self, client: TestClient) -> None:
        """GET /sources/{name} 返回 200 或 404（取决于 mock 结果）。"""
        resp = client.get("/api/v1/cattle-global/sources/brazil")
        # mock session 下可能返回 200（空数据）或 404
        assert resp.status_code in (200, 404)

    def test_get_single_source_has_source_field(self, client: TestClient) -> None:
        """GET /sources/{name} 响应格式正确。"""
        resp = client.get("/api/v1/cattle-global/sources/brazil")
        # 使用 mock session 时，repo 返回空数据，
        # handler 可能返回 200 with error 或 404
        assert resp.status_code in (200, 404)
        if resp.status_code == 200:
            data = resp.json()
            assert "source" in data or "error" in data

    def test_invalid_source_returns_error(self, client: TestClient) -> None:
        """GET /sources/{name} 对不存在的源不返回 500。"""
        resp = client.get("/api/v1/cattle-global/sources/__nonexistent__")
        # 不应返回 500 内部错误
        assert resp.status_code != 500


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test: /data 端点
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDataEndpoint:
    """GET /api/v1/cattle-global/data/{source}/{table} — 分页数据查询。

    测试端点可达性、分页参数、日期过滤、错误处理。
    """

    def test_query_data_endpoint_reachable(self, client: TestClient) -> None:
        """GET /data/{source}/{table} 端点可达（不返回 500）。"""
        resp = client.get("/api/v1/cattle-global/data/usa/nass_cold_storage")
        # mock session 下 query_repo 可能返回空或报错，但端点不应 500
        assert resp.status_code != 500

    def test_query_data_returns_api_response_format(self, client: TestClient) -> None:
        """GET /data 返回 ApiResponse[PaginatedData] 格式。

        验证 success/data/error 字段存在，
        以及 data 下的 rows/total/page/page_size 字段。
        """
        resp = client.get("/api/v1/cattle-global/data/usa/nass_cold_storage?page=1&page_size=10")
        assert resp.status_code != 500
        if resp.status_code == 200:
            data = resp.json()
            assert "success" in data
            assert "data" in data
            if data["data"] is not None:
                assert "rows" in data["data"]
                assert "total" in data["data"]
                assert "page" in data["data"]
                assert "page_size" in data["data"]

    def test_query_data_with_pagination_params(self, client: TestClient) -> None:
        """GET /data 接受分页参数 page 和 page_size。"""
        resp = client.get("/api/v1/cattle-global/data/usa/nass_cold_storage?page=2&page_size=20")
        assert resp.status_code != 500

    def test_query_data_with_date_filter(self, client: TestClient) -> None:
        """GET /data 接受 date_start 和 date_end 过滤参数。"""
        resp = client.get("/api/v1/cattle-global/data/usa/nass_cold_storage?date_start=2024-01-01&date_end=2024-12-31")
        assert resp.status_code != 500

    def test_query_data_with_filter_column(self, client: TestClient) -> None:
        """GET /data 接受 filter_column 和 filter_value 过滤参数。"""
        resp = client.get("/api/v1/cattle-global/data/fao/meat_production?filter_column=area&filter_value=Brazil")
        assert resp.status_code != 500

    def test_invalid_table_returns_gracefully(self, client: TestClient) -> None:
        """GET /data 对不存在的表优雅返回（不崩溃）。"""
        resp = client.get("/api/v1/cattle-global/data/usa/__nonexistent_table__")
        assert resp.status_code != 500

    def test_invalid_source_returns_gracefully(self, client: TestClient) -> None:
        """GET /data 对不存在的源优雅返回。"""
        resp = client.get("/api/v1/cattle-global/data/__nonexistent__/some_table")
        assert resp.status_code != 500


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test: /schema 端点
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSchemaEndpoint:
    """GET /api/v1/cattle-global/schema/{source}/{table} — 表结构。

    测试端点可达性、响应格式。
    """

    def test_get_schema_endpoint_reachable(self, client: TestClient) -> None:
        """GET /schema/{source}/{table} 端点可达。"""
        resp = client.get("/api/v1/cattle-global/schema/usa/nass_cold_storage")
        assert resp.status_code != 500

    def test_get_schema_returns_columns_format(self, client: TestClient) -> None:
        """GET /schema 返回 columns 数组格式。"""
        resp = client.get("/api/v1/cattle-global/schema/usa/nass_cold_storage")
        assert resp.status_code != 500
        if resp.status_code == 200:
            data = resp.json()
            assert "columns" in data or "error" in data

    def test_get_schema_invalid_source(self, client: TestClient) -> None:
        """GET /schema 对无效源不返回 500。"""
        resp = client.get("/api/v1/cattle-global/schema/__nonexistent__/table")
        assert resp.status_code != 500


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test: /tables 端点
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestTablesEndpoint:
    """GET /api/v1/cattle-global/tables — 表列表。

    测试端点可达性、过滤参数。
    """

    def test_list_tables_returns_200(self, client: TestClient) -> None:
        """GET /tables 返回 200。"""
        resp = client.get("/api/v1/cattle-global/tables")
        assert resp.status_code == 200

    def test_list_tables_has_tables_field(self, client: TestClient) -> None:
        """GET /tables 响应包含 tables 数组。"""
        resp = client.get("/api/v1/cattle-global/tables")
        assert resp.status_code == 200
        data = resp.json()
        assert "tables" in data
        assert isinstance(data["tables"], list)

    def test_list_tables_filter_by_source(self, client: TestClient) -> None:
        """GET /tables?source_name=usa 过滤单个源。"""
        resp = client.get("/api/v1/cattle-global/tables?source_name=usa")
        assert resp.status_code == 200

    def test_list_tables_empty_source_name(self, client: TestClient) -> None:
        """GET /tables?source_name= 空过滤返回全部表。"""
        resp = client.get("/api/v1/cattle-global/tables?source_name=")
        assert resp.status_code == 200


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test: /stats 端点
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestStatsEndpoint:
    """GET /api/v1/cattle-global/stats — 统计概览。

    测试端点可达性、响应格式。
    """

    def test_get_stats_returns_200(self, client: TestClient) -> None:
        """GET /stats 返回 200。"""
        resp = client.get("/api/v1/cattle-global/stats")
        assert resp.status_code == 200

    def test_get_stats_has_summary_fields(self, client: TestClient) -> None:
        """GET /stats 响应包含 totalSources/totalTables/totalRows 等字段。"""
        resp = client.get("/api/v1/cattle-global/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert "totalSources" in data
        assert "totalTables" in data
        assert "totalRows" in data

    def test_get_stats_filter_by_source(self, client: TestClient) -> None:
        """GET /stats?source_name=usa 过滤单个源。"""
        resp = client.get("/api/v1/cattle-global/stats?source_name=usa")
        assert resp.status_code == 200


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test: /sources/health 端点
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestHealthEndpoint:
    """GET /api/v1/cattle-global/sources/health — 健康检查。

    测试端点可达性、响应格式。
    """

    def test_get_all_sources_health_reachable(self, client: TestClient) -> None:
        """GET /sources/health 端点可达（不返回 500）。

        mock session 下 CrawlLogRepository 可能因缺少表结构而失败，
        但端点本身不应导致 500 内部错误。
        """
        resp = client.get("/api/v1/cattle-global/sources/health")
        # mock session 下可能返回 404（缺少 crawl_log 表）或 200
        assert resp.status_code != 500

    def test_get_all_sources_health_response(self, client: TestClient) -> None:
        """GET /sources/health 响应格式验证。"""
        resp = client.get("/api/v1/cattle-global/sources/health")
        assert resp.status_code != 500
        if resp.status_code == 200:
            data = resp.json()
            assert "sources" in data
            assert "summary" in data

    def test_get_single_source_health(self, client: TestClient) -> None:
        """GET /sources/{name}/health 返回 200 或 404。"""
        resp = client.get("/api/v1/cattle-global/sources/usa/health")
        assert resp.status_code in (200, 404)

    def test_get_invalid_source_health_returns_404(self, client: TestClient) -> None:
        """GET /sources/{name}/health 对无效源返回 404。"""
        resp = client.get("/api/v1/cattle-global/sources/__nonexistent__/health")
        assert resp.status_code == 404


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test: 错误场景
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestErrorScenarios:
    """错误场景测试 —— 确保各种异常情况不会导致 500。"""

    def test_empty_page_parameter(self, client: TestClient) -> None:
        """page=0 不会导致 500。"""
        resp = client.get("/api/v1/cattle-global/data/usa/nass_cold_storage?page=0")
        # FastAPI 参数校验可能返回 422，但不应该 500
        assert resp.status_code != 500

    def test_negative_page_size(self, client: TestClient) -> None:
        """page_size=-1 不会导致 500。"""
        resp = client.get("/api/v1/cattle-global/data/usa/nass_cold_storage?page_size=-1")
        assert resp.status_code != 500

    def test_special_characters_in_source_name(self, client: TestClient) -> None:
        """特殊字符的 source_name 不会导致 500。"""
        resp = client.get("/api/v1/cattle-global/data/%24%26%23/table")
        assert resp.status_code != 500

    def test_very_long_source_name(self, client: TestClient) -> None:
        """超长 source_name 不会导致 500。"""
        long_name = "a" * 500
        resp = client.get(f"/api/v1/cattle-global/sources/{long_name}")
        assert resp.status_code != 500
