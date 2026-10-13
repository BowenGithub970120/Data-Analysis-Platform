"""futures_discount 期货折价 API 契约测试（handler 级，ADR-049 决策 1）。

与同目录 test_api.py 的分工：后者止步鉴权层；本文件经
``open_contract_client`` 以 dev 用户打进 handler，断言可达、
不崩、信封稳定。底层为 SQLite 仓储，无需外部打桩。

注意：filter-options 家族全部要求 ``supply_type`` 查询参数，
无参探针得 422（路由在、参数缺，冒烟允许）；信封测试带
``supply_type=期货`` 真正触达 handler。handler 内部异常被
捕获进 ``error`` 字段（不 500），故信封恒为 data/error 双键。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "futures_discount"

# 路由数基线（只增不减，与 contract-inventory 同口径：1 router）。
MIN_ROUTES = 5

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/futures-discount/filter-options": ["data", "error"],
    "/api/v1/futures-discount/filter-options/data-sources": ["data", "error"],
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
        """每条 GET 路由不 401/403；缺参端点 422 允许（路由在、参数缺）。"""
        results = await assert_handler_smoke(client, APP_NAME, envelope_keys=ENVELOPE_CONTRACT)
        assert results, "futures_discount 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"futures_discount 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "futures_discount 没有任何 GET 路由可供契约探测"

    async def test_filter_options_envelope(self, client):
        """/filter-options 信封 data/error 稳定，data.origins 为列表。"""
        resp = await client.get("/api/v1/futures-discount/filter-options?supply_type=%E6%9C%9F%E8%B4%A7")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["data", "error"], app_name=APP_NAME)
        assert isinstance(body["data"]["origins"], list)

    async def test_data_sources_envelope(self, client):
        """/filter-options/data-sources 信封 data/error 稳定，data.dataSources 为列表。"""
        resp = await client.get("/api/v1/futures-discount/filter-options/data-sources?supply_type=%E6%9C%9F%E8%B4%A7")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["data", "error"], app_name=APP_NAME)
        assert isinstance(body["data"]["dataSources"], list)

    async def test_parts_envelope(self, client):
        """/filter-options/parts 信封 data/error 稳定（产地不存在时 parts 为空列表）。"""
        resp = await client.get(
            "/api/v1/futures-discount/filter-options/parts?supply_type=%E7%8E%B0%E8%B4%A7&origin=%E5%B7%B4%E8%A5%BF"
        )
        body = assert_contract_response(resp, allowed=(200,), required_keys=["data", "error"], app_name=APP_NAME)
        assert isinstance(body["data"]["parts"], list)

    async def test_factory_codes_envelope(self, client):
        """/filter-options/factory-codes 信封 data/error 稳定，data.factoryCodes 为列表。"""
        resp = await client.get(
            "/api/v1/futures-discount/filter-options/factory-codes"
            "?supply_type=%E7%8E%B0%E8%B4%A7&origin=%E5%B7%B4%E8%A5%BF&part=%E5%89%8D%E8%82%A9"
        )
        body = assert_contract_response(resp, allowed=(200,), required_keys=["data", "error"], app_name=APP_NAME)
        assert isinstance(body["data"]["factoryCodes"], list)
