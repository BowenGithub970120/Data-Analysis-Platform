"""gateway 交易网关 API 契约测试（handler 级，ADR-049 决策 1）。

探测基线（2026-10-13 实测）：6 条 GET —— ``/health`` 200（``gateways`` 信封），
其余 5 条因缺必需查询参数（account_id 等）由 FastAPI 参数校验拦在 handler 之前
返回 **400**。400 是**契约的一部分**（参数校验生效的证明），故显式列入
``allowed``；真正要防的 401/403（没打进去）与 5xx（handler 崩溃）仍然判红。

注意：本 app 不连真实券商网关（未配置凭证），400 路径不会触发外部调用。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "gateway"

# 路由数基线（只增不减，与 contract-inventory 同口径）。
MIN_ROUTES = 16

# 400 = 缺必需查询参数（FastAPI 校验），与 404/422 同为"路由在、参数不足"。
ALLOWED = (200, 400, 404, 422)

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/gateway/health": ["gateways"],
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
        """每条 GET 路由都不 401/403、不 5xx；400（缺参数）视为契约内。"""
        results = await assert_handler_smoke(client, APP_NAME, allowed=ALLOWED, envelope_keys=ENVELOPE_CONTRACT)
        assert results, "gateway 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, f"gateway 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配再下调基线"
        assert get_paths_of(APP_NAME), "gateway 没有任何 GET 路由可供契约探测"

    async def test_health_envelope(self, client):
        """/gateway/health 信封 gateways 稳定。"""
        resp = await client.get("/api/v1/gateway/health")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["gateways"], app_name=APP_NAME)
        assert isinstance(body["gateways"], (list, dict))
