"""llm_settings 大模型配置 API 契约测试（handler 级，ADR-049 决策 1）。

契约首跑实证修复（2026-10-13）：``PromptRepository.seed_builtin``
调用了 SQLAlchemy 不存在的 ``.scalar_first()``（应为 ``.scalars().first()``），
导致 GET /prompts 在开发环境必 500（探针在真实数据目录复现，
非测试环境假象）。修复后本测试锁其信封。

``/providers/{id}/key`` 无确认参数时业务拒绝返回 400——
handler 已达，冒烟容忍（与 404/422 同类：路由在、请求被拒）。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "llm_settings"

# 路由数基线（只增不减，与 contract-inventory 同口径：1 router 三子路由）。
MIN_ROUTES = 19

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/llm/providers": ["providers"],
    "/api/v1/llm/provider-types": ["types"],
    "/api/v1/llm/prompts": ["templates"],
    "/api/v1/llm/usage/summary": ["avgLatency", "completionTokens", "estimatedCost", "promptTokens", "requests"],
    "/api/v1/llm/usage/logs": ["logs", "page", "pageSize", "total"],
    "/api/v1/llm/all-models": ["models", "providers"],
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
        """每条 GET 路由不 401/403、不 5xx；400 为业务拒绝（key 需确认），容忍。"""
        results = await assert_handler_smoke(
            client, APP_NAME, allowed=(200, 404, 422, 400), envelope_keys=ENVELOPE_CONTRACT
        )
        assert results, "llm_settings 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"llm_settings 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "llm_settings 没有任何 GET 路由可供契约探测"

    async def test_providers_envelope(self, client):
        """/providers 信封 providers 稳定（Pydantic response_model，Key 脱敏）。"""
        resp = await client.get("/api/v1/llm/providers")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["providers"], app_name=APP_NAME)
        assert isinstance(body["providers"], list)

    async def test_prompts_envelope(self, client):
        """/prompts 信封 templates 稳定（曾因 scalar_first 必 500，见模块 docstring）。"""
        resp = await client.get("/api/v1/llm/prompts")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["templates"], app_name=APP_NAME)
        assert isinstance(body["templates"], list)

    async def test_usage_summary_envelope(self, client):
        """/usage/summary 信封五个统计键稳定。"""
        resp = await client.get("/api/v1/llm/usage/summary")
        assert_contract_response(
            resp,
            allowed=(200,),
            required_keys=["avgLatency", "completionTokens", "estimatedCost", "promptTokens", "requests"],
            app_name=APP_NAME,
        )
