"""strategies API 契约冒烟测试。

由占位存根升级而来（2026-09-26，L05）。原存根的内容是：请求 `/api/health`
并接受 `200/401/404` —— 它校验的是**全局健康端点**，与本 app 毫无关系，
而且接受 404，意味着**即使本 app 的路由全部消失，这个测试照样通过**。
于是"每个 app 都有 API 层测试"这个印象是假的：加数据源/加功能时，
API 层实际上没有回归网。

现在改为对本 app **真实挂载的每条 GET 路由**发一次请求，断言不出现 5xx / 404。
401/403/422 都算合格（路由存在，只是缺鉴权或参数不合法）。

基线：当前 strategies 挂载 116 条路由，其中 35 条 GET。
MIN_ROUTES 只增不减 —— 它防的是"某次重构把整个 app 的路由弄丢了"。

⚠️ 2026-11-02：``/api/strategies/*``（内存假实现路由面）已整体删除 ——
它背后是 ``InMemoryStrategyRepository``（内存 dict，不落库），与真库路由
``/api/strategy/*`` 语义重叠且前端零调用。基线随之由 111 下调至 110。
"""

import pytest
from httpx import ASGITransport, AsyncClient

from backend.src.shared.testing.api_contract import (
    app_routes_of,
    assert_contract_smoke,
    get_paths_of,
)

APP_NAME = "strategies"

# 路由数基线（只增不减）。下降说明有路由整体消失，需先解释再改这个数字。
# 2026-11-02：删除内存假实现路由面 /api/strategies/* 后由 111 下调至 110。
MIN_ROUTES = 110


@pytest.mark.anyio
class TestAPIEndpoints:
    """API 契约冒烟：路由存在性 + 不崩。"""

    @pytest.fixture
    async def client(self):
        # ASGITransport 的客户端地址是 127.0.0.1，会命中本地开发鉴权豁免
        # （auth._is_localhost_request），请求因此真进 handler；而测试进程的
        # 数据目录被重定向到临时区、没有表。必须先引导 schema，否则首个查库
        # 的 GET（/api/strategy/{id}）就会以 no such table 冒泡。
        from backend.src.shared.testing.schema import ensure_test_schema

        ensure_test_schema()

        from backend.main import app

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac

    def test_app_has_routes(self):
        """strategies 必须挂载到路由，且不低于基线数量。"""
        routes = app_routes_of(APP_NAME)
        assert routes, "strategies 未挂载任何路由（装配失败？见 router_registry 装配统计）"
        assert len(routes) >= MIN_ROUTES, (
            f"strategies 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：有路由整体消失，"
            "先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "strategies 没有任何 GET 路由可供冒烟"

    async def test_get_routes_do_not_500_or_404(self, client):
        """strategies 的每条 GET 路由都不能返回 5xx 或 404。"""
        await assert_contract_smoke(client, APP_NAME)
