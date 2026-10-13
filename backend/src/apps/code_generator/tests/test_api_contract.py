"""code_generator 代码生成 API 契约测试（handler 级，ADR-049 决策 1）。

GET 面全部走 ``safe_api_call`` + ``{data, success}`` 信封。
``/table-select`` 的 introspector 在库不可用时回退 mock 表
（``_check_db_available`` → ``_mock_tables``），测试环境确定性 200。
``/column-list`` 与 ``/view`` 有必需查询参数，无参探针得 422
（路由在、参数缺，冒烟允许）；信封测试带参真正触达 handler。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "code_generator"

# 路由数基线（只增不减，与 contract-inventory 同口径：1 router）。
MIN_ROUTES = 12

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/code-gen/selects": ["data", "success"],
    "/api/v1/code-gen/table-select": ["data", "success"],
    "/api/v1/code-gen/list": ["data", "page", "pageSize", "success", "total"],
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
        assert results, "code_generator 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"code_generator 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "code_generator 没有任何 GET 路由可供契约探测"

    async def test_selects_envelope(self, client):
        """/selects 信封 data/success 稳定（静态选项，无 IO）。"""
        resp = await client.get("/api/v1/code-gen/selects")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["data", "success"], app_name=APP_NAME)
        assert body["success"] is True

    async def test_table_select_envelope(self, client):
        """/table-select 信封 data/success 稳定（库不可用时回退 mock 表）。"""
        resp = await client.get("/api/v1/code-gen/table-select")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["data", "success"], app_name=APP_NAME)
        assert body["success"] is True
        assert isinstance(body["data"], list)

    async def test_list_envelope(self, client):
        """/list 信封 data/page/pageSize/success/total 稳定（分页结构）。"""
        resp = await client.get("/api/v1/code-gen/list?page=1&pageSize=20")
        body = assert_contract_response(
            resp,
            allowed=(200,),
            required_keys=["data", "page", "pageSize", "success", "total"],
            app_name=APP_NAME,
        )
        assert body["success"] is True
        assert isinstance(body["data"], list)

    async def test_column_list_envelope(self, client):
        """/column-list?tableName= 信封 data/success 稳定（mock 库下返回推断列）。"""
        resp = await client.get("/api/v1/code-gen/column-list?tableName=users")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["data", "success"], app_name=APP_NAME)
        assert body["success"] is True
