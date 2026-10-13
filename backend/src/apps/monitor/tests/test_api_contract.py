"""monitor API 契约测试（handler 级，ADR-049 决策 1 试点）。

与同目录 ``test_api.py`` 的分工：
  · test_api.py       —— 路由存在性冒烟，请求止步于鉴权层（401 也算过）；
  · 本文件            —— 经 ``open_contract_client`` 以 dev 用户真正打进
                         handler，断言三件事：
                         1. 每条 GET 路由可达（不 401/403）且不崩（不 5xx）；
                         2. 代表端点的响应信封键稳定（schema 漂移即红）；
                         3. 路由数不低于基线（防重构整体丢路由）。

外部依赖策略：ip-whitelist / quant-summary 回退路径走 Supabase，
本测试 patch 成确定性桩（无网络、无本机 .env 依赖），桩镜像
``_NullSupabaseQuery`` 的完整方法面（select/eq/ilike/order/range/
maybe_single/execute）—— 2026-10-12 首跑即实证降级客户端缺
``maybe_single``/``ilike``/``count``（helpers.py，已修）：Supabase
未配置时 GET /ip-whitelist/config 必 500。桩与真客户端保持同面，
是防"降级路径再次腐烂"的正交保险。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "monitor"

# 路由数基线（只增不减，与 test_api.py 同口径）。
MIN_ROUTES = 26

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/monitor/alerts": [],  # list[AlertResponse] 裸列表，键断言走 expect_type
    "/api/v1/monitor/quant-summary": ["success", "data"],
    "/api/v1/notification/configs": ["code", "data", "message"],
    "/api/v1/monitor/ip-whitelist": ["data"],
}


class _StubResult:
    def __init__(self, data=None, count=0):
        self.data = data if data is not None else []
        self.count = count


class _StubQuery:
    def select(self, *a, **k):
        return self

    def eq(self, *a, **k):
        return self

    def ilike(self, *a, **k):
        return self

    def gte(self, *a, **k):
        return self

    def order(self, *a, **k):
        return self

    def range(self, *a, **k):
        return self

    def limit(self, *a, **k):
        return self

    def single(self, *a, **k):
        return self

    def maybe_single(self, *a, **k):
        return self

    def execute(self):
        return _StubResult([], 0)


class _StubSupabase:
    def table(self, name, *a, **k):
        return _StubQuery()


@pytest.fixture
def stub_supabase(monkeypatch):
    """把 monitor 两个模块里的 Supabase 客户端替换成确定性桩。"""
    monkeypatch.setattr(
        "backend.src.apps.monitor.api.ip_whitelist_controller.get_supabase",
        lambda: _StubSupabase(),
    )
    monkeypatch.setattr(
        "backend.src.apps.monitor.api.controllers._get_supabase",
        lambda: _StubSupabase(),
    )


@pytest.mark.anyio
class TestHandlerContract:
    """handler 级契约：可达 + 不崩 + 信封稳定。"""

    @pytest.fixture
    async def client(self):
        ensure_test_schema()
        async with open_contract_client() as ac:
            yield ac

    async def test_get_routes_reach_handler(self, client, stub_supabase):
        """每条 GET 路由都不 401/403（打进 handler）、不 5xx（handler 不崩）。"""
        results = await assert_handler_smoke(
            client,
            APP_NAME,
            envelope_keys={k: v for k, v in ENVELOPE_CONTRACT.items() if v},
        )
        assert results, "monitor 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client, stub_supabase):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"monitor 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "monitor 没有任何 GET 路由可供契约探测"

    async def test_alerts_envelope(self, client, stub_supabase):
        """/alerts 返回 AlertResponse 列表（裸列表，无信封）。"""
        resp = await client.get("/api/v1/monitor/alerts")
        assert_contract_response(resp, allowed=(200,), expect_type=list, app_name=APP_NAME)

    async def test_quant_summary_envelope(self, client, stub_supabase):
        """/quant-summary 信封键 success/data 稳定。"""
        resp = await client.get("/api/v1/monitor/quant-summary")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["success", "data"], app_name=APP_NAME)
        assert body["success"] is True

    async def test_notification_configs_envelope(self, client, stub_supabase):
        """/notification/configs 信封键 code/data/message 稳定。"""
        resp = await client.get("/api/v1/notification/configs")
        assert_contract_response(resp, allowed=(200,), required_keys=["code", "data", "message"], app_name=APP_NAME)

    async def test_ip_whitelist_envelope(self, client, stub_supabase):
        """/ip-whitelist 信封 data.records/total/current/size 稳定（桩数据）。"""
        resp = await client.get("/api/v1/monitor/ip-whitelist?page=1&size=20")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["data"], app_name=APP_NAME)
        assert set(body["data"]) >= {"records", "total", "current", "size"}, (
            f"ip-whitelist data 子结构漂移：实际键 {sorted(body['data'])}"
        )
