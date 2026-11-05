"""datacenter 数据中心 API 契约测试（handler 级，ADR-049 决策 1）。

实测（2026-10-13 探针）：DDD ``controllers.py`` 的 /sources 先注册，
同前缀的 legacy ``data_center_router.py`` /sources 被遮蔽——
契约锁的是**实际被服务**的那一个（data/success/total 信封）。
legacy router 的 /quality/{source_id}/{table_name} 仍挂载且被服务
（code/data/message 信封），但其挂载前缀是 /api/quant/datacenter，
与 DDD controllers 的 /api/datacenter 是两个不同 URL 空间。
按 id 查询时 HTTP 仍为 200、信封里 code=404（空库）。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "datacenter"

# 路由数基线（只增不减，与 contract-inventory 同口径：2 router）。
MIN_ROUTES = 27

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/datacenter/sources": ["data", "success", "total"],
    "/api/datacenter/sources/1/tables": ["data", "success", "total"],
    "/api/datacenter/tasks": ["data", "success", "total"],
    "/api/quant/datacenter/quality/1/1": ["code", "data", "message"],
}


@pytest.mark.anyio
class TestHandlerContract:
    """handler 级契约：可达 + 不崩 + 信封稳定。"""

    @pytest.fixture
    async def client(self):
        ensure_test_schema()
        async with open_contract_client() as ac:
            yield ac

    async def test_get_routes_reach_handler(self, client):
        """每条 GET 路由都不 401/403（打进 handler）、不 5xx（handler 不崩）。"""
        results = await assert_handler_smoke(client, APP_NAME, envelope_keys=ENVELOPE_CONTRACT)
        assert results, "datacenter 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"datacenter 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "datacenter 没有任何 GET 路由可供契约探测"

    async def test_sources_envelope(self, client):
        """/sources 信封 data/success/total 稳定（DDD DataSourceQueryHandler，实际被服务）。"""
        resp = await client.get("/api/datacenter/sources?page=1&pageSize=20")
        body = assert_contract_response(
            resp, allowed=(200,), required_keys=["data", "success", "total"], app_name=APP_NAME
        )
        assert body["success"] is True
        assert isinstance(body["data"], list)

    async def test_source_tables_envelope(self, client):
        """/sources/{id}/tables 信封 data/success/total 稳定（不存在 source 返回空列表）。"""
        resp = await client.get("/api/datacenter/sources/1/tables?page=1&pageSize=20")
        body = assert_contract_response(
            resp, allowed=(200,), required_keys=["data", "success", "total"], app_name=APP_NAME
        )
        assert body["success"] is True

    async def test_tasks_envelope(self, client):
        """/tasks 信封 data/success/total 稳定（SyncTaskQueryHandler）。"""
        resp = await client.get("/api/datacenter/tasks?page=1&pageSize=20")
        body = assert_contract_response(
            resp, allowed=(200,), required_keys=["data", "success", "total"], app_name=APP_NAME
        )
        assert body["success"] is True

    async def test_quality_envelope(self, client):
        """legacy router 的 /quality 信封 code/data/message 稳定（前缀 /api/quant/datacenter）。"""
        resp = await client.get("/api/quant/datacenter/quality/1/1")
        assert_contract_response(resp, allowed=(200,), required_keys=["code", "data", "message"], app_name=APP_NAME)
