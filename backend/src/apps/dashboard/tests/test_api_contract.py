"""dashboard 仪表盘 API 契约测试（handler 级，ADR-049 决策 1）。

两个 GET 均走 ``success()`` 统一信封，响应经中间件增强
（附带 status/timestamp/trace_id）——契约只锁业务三键
code/data/message，不与中间件字段耦合。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "dashboard"

# 路由数基线（只增不减，与 contract-inventory 同口径：2 router 各 1 端点）。
MIN_ROUTES = 2

# 信封契约：200 响应必须包含的键（中间件还会附 status/timestamp/trace_id，不锁）。
ENVELOPE_CONTRACT = {
    "/api/v1/quant/dashboard/overview": ["code", "data", "message"],
    "/api/v1/dashboard/console-summary": ["code", "data", "message"],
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
        assert results, "dashboard 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"dashboard 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "dashboard 没有任何 GET 路由可供契约探测"

    async def test_overview_envelope(self, client):
        """/quant/dashboard/overview 信封 code/data/message 稳定。"""
        resp = await client.get("/api/v1/quant/dashboard/overview")
        body = assert_contract_response(
            resp, allowed=(200,), required_keys=["code", "data", "message"], app_name=APP_NAME
        )
        assert body["code"] == 200

    async def test_console_summary_envelope(self, client):
        """/dashboard/console-summary 信封 code/data/message 稳定（失败也走 success 信封）。"""
        resp = await client.get("/api/v1/dashboard/console-summary")
        body = assert_contract_response(
            resp, allowed=(200,), required_keys=["code", "data", "message"], app_name=APP_NAME
        )
        assert set(body["data"]) >= {"kpi", "map_data"}
