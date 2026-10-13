"""performance 盈亏平衡 API 契约测试（handler 级，ADR-049 决策 1）。

本 app 的 GET 面只有 2 条（break-even 场景列表/详情），仓储是**裸 sqlite**
（``backtest/infrastructure/break_even_repository.py`` 的 ``CREATE TABLE IF NOT
EXISTS``），不在 ORM metadata 里 —— 因此必须走组合根 ``init_all_databases()``
（它会调 ``break_even_service.init_db``）才能建出 ``break_even_scenarios``。
这正是 ``ensure_test_schema`` 复用官方 bootstrap 而不手写 create_all 的理由。

探测基线（2026-10-13 实测）：列表 200（data/success），详情按 id 404（空库）。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "performance"

# 路由数基线（只增不减，与 contract-inventory 同口径）。
MIN_ROUTES = 14

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/break-even/scenarios": ["data", "success"],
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
        assert results, "performance 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"performance 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配再下调基线"
        )
        assert get_paths_of(APP_NAME), "performance 没有任何 GET 路由可供契约探测"

    async def test_scenarios_envelope(self, client):
        """/break-even/scenarios 信封 data/success 稳定。"""
        resp = await client.get("/api/v1/break-even/scenarios")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["data", "success"], app_name=APP_NAME)
        assert body["success"] is True
        assert isinstance(body["data"], list)
