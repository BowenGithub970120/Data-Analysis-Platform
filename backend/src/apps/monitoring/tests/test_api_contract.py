"""monitoring 量化告警 API 契约测试（handler 级，ADR-049 决策 1）。

与同目录骨架测试的分工：骨架覆盖 domain/application 内存实现，
本文件经 ``open_contract_client`` 以 R_SUPER dev 用户真正打进
``/api/v1/alerts`` 全部 GET handler，断言可达、不崩、信封稳定。
底层为 SQLite（AlertRepository → SessionLocal），无需外部打桩。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "monitoring"

# 路由数基线（只增不减，与 contract-inventory 同口径：1 router）。
MIN_ROUTES = 13

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/alerts/rules": ["ok", "data", "total"],
    "/api/v1/alerts/history": ["ok", "data", "total"],
    "/api/v1/alerts/metrics/supported": ["ok", "data"],
    "/api/v1/alerts/channel-settings": ["ok", "data"],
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
        assert results, "monitoring 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"monitoring 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "monitoring 没有任何 GET 路由可供契约探测"

    async def test_rules_envelope(self, client):
        """GET /rules 信封 ok/data/total 稳定（AlertService.list_rules）。"""
        resp = await client.get("/api/v1/alerts/rules")
        body = assert_contract_response(resp, allowed=(200,), app_name=APP_NAME)
        assert body["ok"] is True
        assert isinstance(body["data"], list)

    async def test_history_envelope(self, client):
        """GET /history 信封 ok/data/total 稳定。"""
        resp = await client.get("/api/v1/alerts/history")
        body = assert_contract_response(resp, allowed=(200,), app_name=APP_NAME)
        assert body["ok"] is True
        assert isinstance(body["data"], list)

    async def test_supported_metrics_envelope(self, client):
        """GET /metrics/supported 信封 ok/data 稳定（静态指标清单）。"""
        resp = await client.get("/api/v1/alerts/metrics/supported")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["ok", "data"], app_name=APP_NAME)
        assert body["ok"] is True

    async def test_channel_settings_envelope(self, client):
        """GET /channel-settings 信封 ok/data 稳定。"""
        resp = await client.get("/api/v1/alerts/channel-settings")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["ok", "data"], app_name=APP_NAME)
        assert body["ok"] is True
