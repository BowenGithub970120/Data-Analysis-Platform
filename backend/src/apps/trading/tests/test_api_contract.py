"""trading 交易域 API 契约测试（handler 级，ADR-049 决策 1）。

底层为 SQLite 仓储（ORM 模型在 ``backend/src/db/models``）。测试进程的临时
数据根**没有表**，handler 首次查库会撞 ``no such table`` —— 因此本文件在
fixture 里先调 ``ensure_test_schema()``（复用组合根 ``init_all_databases``，
与 main.py lifespan 同一入口），让契约真正落在 handler 行为上而非环境缺口上。

探测基线（2026-10-13 实测）：13 条 GET，全部 200/404/422，无 5xx。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "trading"

# 路由数基线（只增不减，与 contract-inventory 同口径：app_routes_of 计数）。
MIN_ROUTES = 28

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/exchange/accounts": ["code", "data", "message"],
    "/api/v1/paper/accounts": ["data"],
    "/api/v1/risk/overview": ["active_rules", "rules", "total_rules", "triggered_rules"],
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
        assert results, "trading 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"trading 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "trading 没有任何 GET 路由可供契约探测"

    async def test_risk_overview_envelope(self, client):
        """/risk/overview 四键信封稳定。"""
        resp = await client.get("/api/v1/risk/overview")
        body = assert_contract_response(
            resp,
            allowed=(200,),
            required_keys=["active_rules", "rules", "total_rules", "triggered_rules"],
            app_name=APP_NAME,
        )
        assert isinstance(body["rules"], list)
