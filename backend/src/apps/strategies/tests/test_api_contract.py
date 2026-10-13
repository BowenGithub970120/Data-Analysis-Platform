"""strategies 因子/策略域 API 契约测试（handler 级，ADR-049 决策 1）。

探测基线（2026-10-13 实测，34 条 GET）：加 schema bootstrap 后**无 5xx** ——
非 200 全部是 404（空库按 id 查询不到资源，handler 未崩）。

排除项
------
``industry-classification``（2 条：``/api/v1/factor/...`` 与无前缀重复挂载面）
单次 **26.9s**（实测），两条合计 ~53s，与 macro 的 ``/report`` 同属重计算端点，
显式排除探测；装配由路由表保证，行为由 app 自有测试覆盖。

补充事实：本 app 的路由存在**双挂载面**（``/api/v1/factor/*`` 与裸
``/definitions`` 等），两套路径都进了契约探测 —— 若未来下线旧面，路由数基线
会掉，那正是这个测试要报的信号。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "strategies"

# 路由数基线（只增不减，与 contract-inventory 同口径）。
MIN_ROUTES = 111

# 重计算端点：单次 26.9s，两个挂载面合计 ~53s。
EXCLUDE = ("industry-classification",)

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/factor/catalog": ["data", "error", "message"],
    "/api/v1/factor/status": ["data", "error", "message"],
    "/api/v1/factor/operators": ["operators", "total"],
    "/api/v1/strategies/": ["items", "page", "page_size", "total", "total_pages"],
    "/api/v1/strategy/registry": ["data", "ok", "sources", "total"],
    "/api/v1/strategy-templates": ["code", "data", "message"],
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
        """每条 GET 路由（除重计算端点）都不 401/403、不 5xx。"""
        results = await assert_handler_smoke(
            client,
            APP_NAME,
            envelope_keys=ENVELOPE_CONTRACT,
            exclude_substr=EXCLUDE,
        )
        assert results, "strategies 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app（或某个挂载面）的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"strategies 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "strategies 没有任何 GET 路由可供契约探测"

    async def test_strategies_list_envelope(self, client):
        """/strategies/ 分页信封稳定。"""
        resp = await client.get("/api/v1/strategies/")
        body = assert_contract_response(
            resp,
            allowed=(200,),
            required_keys=["items", "page", "page_size", "total", "total_pages"],
            app_name=APP_NAME,
        )
        assert isinstance(body["items"], list)
