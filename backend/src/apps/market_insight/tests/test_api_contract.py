"""market_insight 市场洞察 API 契约测试（handler 级，ADR-049 决策 1）。

GET 面以 ``{data}`` 单键信封为主（个别带 error）。两个重计算端点
显式排除探测——2026-10-13 实测（pytest 临时数据根）：

  · ``/analyze`` —— 默认 Excel 整簿结构分析，单次 16.3s；
  · ``/report`` —— SARIMAX 网格搜索，单次 89.5s。

二者装配由路由表保证，行为由 app 自有测试覆盖。底层为 SQLite +
配置表，无需外部打桩。

注：本测试的绿依赖请求副作用建表（/analyze 等先行请求会在临时
数据根建出 market_import_monthly / model_performance_log）——
脱离 pytest 直接发请求时这些表不存在会 500，这是测试环境机制，
非缺陷。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "market_insight"

# 路由数基线（只增不减，与 contract-inventory 同口径：2 router）。
MIN_ROUTES = 29

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/market-insight/models": ["data", "error"],
    "/api/v1/market-insight/source-config": ["data"],
    "/api/v1/market-insight/runtime-config": ["data"],
    "/api/v1/market-insight/factor-indicators": ["data"],
    "/api/v1/market-insight/history-table": ["data"],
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
        """每条 GET 路由（除 /analyze、/report 重计算端点）都不 401/403、不 5xx。"""
        results = await assert_handler_smoke(
            client, APP_NAME, envelope_keys=ENVELOPE_CONTRACT, exclude_substr=("/analyze", "/report")
        )
        assert results, "market_insight 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"market_insight 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "market_insight 没有任何 GET 路由可供契约探测"

    async def test_models_envelope(self, client):
        """/models 信封 data/error 稳定（模型目录）。"""
        resp = await client.get("/api/v1/market-insight/models")
        assert_contract_response(resp, allowed=(200,), required_keys=["data", "error"], app_name=APP_NAME)

    async def test_source_config_envelope(self, client):
        """/source-config 信封 data 稳定（无配置时为 null/默认值，键仍在）。"""
        resp = await client.get("/api/v1/market-insight/source-config")
        assert_contract_response(resp, allowed=(200,), required_keys=["data"], app_name=APP_NAME)

    async def test_runtime_config_envelope(self, client):
        """/runtime-config 信封 data 稳定。"""
        resp = await client.get("/api/v1/market-insight/runtime-config")
        assert_contract_response(resp, allowed=(200,), required_keys=["data"], app_name=APP_NAME)

    async def test_factor_indicators_envelope(self, client):
        """/factor-indicators 信封 data 稳定。"""
        resp = await client.get("/api/v1/market-insight/factor-indicators")
        assert_contract_response(resp, allowed=(200,), required_keys=["data"], app_name=APP_NAME)
