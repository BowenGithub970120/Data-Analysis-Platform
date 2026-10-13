"""system 系统域 API 契约测试（handler 级，ADR-049 决策 1）。

探测基线（2026-10-13 实测，72 条 GET / 31.8s）：50×200、10×422、7×400、
1×404、3×500、1×503。

排除项（均非 handler 缺陷，已在探针中定性）
------------------------------------------
· ``/api/v1/base-data/*``（3 条）：``base_data.db`` 是独立库文件，不在组合根
  ``init_all_databases()`` 的 bootstrap 覆盖内，测试环境无此文件 → 500
  「基础数据库不存在」。生产库存在该表，属测试环境缺口，不是 handler bug。
· ``/api/v1/cache/keys/{key}``：缓存后端未启用时 handler **显式** 抛 503
  「缓存服务不可用」（system/api/cache.py:84 等），是设计响应而非崩溃；
  ``/cache/keys``（列表）与 ``/cache/stats`` 仍 200，覆盖在契约内。

易注意：easyxt 面（~20 条）在无 QMT/xtquant 环境下走备用数据源，返回
``count/data/error/message`` 信封，单条最慢 7.8s（stock-list）。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "system"

# 路由数基线（只增不减，与 contract-inventory 同口径）。
MIN_ROUTES = 129

# 排除：独立库未 bootstrap（base-data）+ 显式 503（缓存未启用）。
EXCLUDE = (
    "/api/v1/base-data/",
    "/api/v1/cache/keys/1",
)

# 400 = 缺必需查询参数（FastAPI 校验），属契约内。
ALLOWED = (200, 400, 404, 422)

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/dict/types": ["current", "records", "size", "total"],
    "/api/v1/dict/items": ["current", "records", "size", "total"],
    "/api/v1/cache/stats": ["message", "status"],
    "/api/v1/cache/ttl-profiles": ["data", "status"],
    "/api/v1/easyxt/market/sectors": ["count", "data", "error", "message"],
    "/health": ["cache_enabled", "status"],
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
        """每条 GET 路由（除已定性排除项）都不 401/403、不 5xx。"""
        results = await assert_handler_smoke(
            client,
            APP_NAME,
            allowed=ALLOWED,
            envelope_keys=ENVELOPE_CONTRACT,
            exclude_substr=EXCLUDE,
        )
        assert results, "system 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"system 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "system 没有任何 GET 路由可供契约探测"

    async def test_dict_types_envelope(self, client):
        """/dict/types 分页信封稳定。"""
        resp = await client.get("/api/v1/dict/types")
        body = assert_contract_response(
            resp,
            allowed=(200,),
            required_keys=["current", "records", "size", "total"],
            app_name=APP_NAME,
        )
        assert isinstance(body["records"], list)
