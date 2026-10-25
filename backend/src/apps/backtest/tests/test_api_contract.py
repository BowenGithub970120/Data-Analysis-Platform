"""backtest 回测域 API 契约测试（handler 级，ADR-049 决策 1）。

底层为 ORM 仓储（quant_backtests / quant_backtest_comparisons 等，
模型在 ``backend/src/db/models/backtest_ddd.py``、``comparison.py``）。
测试进程临时数据根无表 → fixture 先 ``ensure_test_schema()``（组合根
``init_all_databases``，与生产同一 bootstrap 路径，幂等）。

探测基线（2026-10-25 实测）：16 条 GET —— 列表类 200，按 id 查询在空库
404（handler 未崩），library-strategies/{id}/code 404，无 5xx。
（2026-10-25 Q0-1：删除 backtest/api/performance_router.py 假数据面，
总路由 45→41、GET 18→16，ADR-053。）
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "backtest"

# 路由数基线（只增不减，与 contract-inventory 同口径）。
# 2026-10-25 Q0-1（ADR-053）：45→41（删 backtest mock performance_router 4 端点）。
MIN_ROUTES = 41

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/backtest/": ["items", "page", "page_size", "total"],
    "/api/v1/comparison/": ["items", "total"],
    "/api/v1/backtrader/history": ["data", "page", "page_size", "total"],
    "/api/v1/experiment/list": ["code", "data", "message"],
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
        assert results, "backtest 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"backtest 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "backtest 没有任何 GET 路由可供契约探测"

    async def test_backtest_list_envelope(self, client):
        """/backtest/ 分页信封稳定（items/page/page_size/total）。"""
        resp = await client.get("/api/v1/backtest/")
        body = assert_contract_response(
            resp,
            allowed=(200,),
            required_keys=["items", "page", "page_size", "total"],
            app_name=APP_NAME,
        )
        assert isinstance(body["items"], list)
