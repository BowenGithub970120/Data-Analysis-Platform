"""business 利润分析 API 契约测试（handler 级，ADR-049 决策 1）。

与同目录 test_api.py 的分工：后者止步鉴权层；本文件经
``open_contract_client`` 以 R_SUPER dev 用户打进 handler
（R_SUPER 走 admin 豁免，非 admin 用户会被 403——正是
契约要锁的行为），断言可达、不崩、信封稳定。
底层为 SQLite 仓储，无需外部打桩。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "business"

# 路由数基线（只增不减，与 contract-inventory 同口径：1 router）。
MIN_ROUTES = 7

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/business/profit/records": ["records", "total", "success", "data"],
    "/api/v1/business/profit/draft": ["data"],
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
        assert results, "business 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"business 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "business 没有任何 GET 路由可供契约探测"

    async def test_records_envelope(self, client):
        """/records 信封 records/total/success/data 稳定（BusinessQueryHandler.handle_list）。"""
        resp = await client.get("/api/v1/business/profit/records?page=1&pageSize=20")
        body = assert_contract_response(
            resp, allowed=(200,), required_keys=["records", "total", "success", "data"], app_name=APP_NAME
        )
        assert body["success"] is True
        assert isinstance(body["records"], list) and isinstance(body["data"], list)

    async def test_draft_envelope(self, client):
        """/draft 信封 data 稳定（无草稿时为 None，键仍在 = schema 未漂移）。"""
        resp = await client.get("/api/v1/business/profit/draft")
        assert_contract_response(resp, allowed=(200,), required_keys=["data"], app_name=APP_NAME)
