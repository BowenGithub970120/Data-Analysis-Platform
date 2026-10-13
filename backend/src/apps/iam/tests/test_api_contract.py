"""iam 认证授权 API 契约测试（handler 级，ADR-049 决策 1）。

与同目录 test_api.py 的分工：后者止步鉴权层；本文件经
``open_contract_client`` 以 R_SUPER dev 用户打进 handler——
R_SUPER 带 ``app_metadata.role=R_SUPER``（auth.py:656-657），
恰好覆盖 ``/users/list`` 的 admin 校验分支（非 admin 会 403，
那正是契约要锁的行为）。响应经 Pydantic response_model 校验，
信封漂移会直接 500/422。底层为 SQLite 仓储，无需外部打桩。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "iam"

# 路由数基线（只增不减，与 contract-inventory 同口径：1 router 多前缀）。
MIN_ROUTES = 27

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/iam/users/list": ["data", "total", "page", "pageSize", "success"],
    "/api/v1/iam/roles/list": ["data", "success"],
    "/api/v1/iam/permissions/list": ["data", "success"],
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
        assert results, "iam 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"iam 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "iam 没有任何 GET 路由可供契约探测"

    async def test_users_list_envelope(self, client):
        """/users/list 信封 data/total/page/pageSize/success 稳定（Pydantic response_model）。"""
        resp = await client.get("/api/v1/iam/users/list?page=1&pageSize=20")
        body = assert_contract_response(
            resp,
            allowed=(200,),
            required_keys=["data", "total", "page", "pageSize", "success"],
            app_name=APP_NAME,
        )
        assert body["success"] is True
        assert isinstance(body["data"], list)

    async def test_roles_list_envelope(self, client):
        """/roles/list 信封 data/success 稳定。"""
        resp = await client.get("/api/v1/iam/roles/list")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["data", "success"], app_name=APP_NAME)
        assert body["success"] is True

    async def test_permissions_list_envelope(self, client):
        """/permissions/list 信封 data/success 稳定。"""
        resp = await client.get("/api/v1/iam/permissions/list")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["data", "success"], app_name=APP_NAME)
        assert body["success"] is True
