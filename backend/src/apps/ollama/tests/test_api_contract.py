"""ollama 本地模型服务 API 契约测试（handler 级，ADR-049 决策 1）。

为什么不用 app 级冒烟
---------------------
本 app 只有 3 条 GET，其中 2 条（``/models``、``/openai/models``）要连
**本机 ollama/openai 兼容服务**；服务未启动时 handler 返回 **502 网关错误**
（实测 2026-10-13，耗时 ~2.3s）。502 是设计行为而非 handler 崩溃，因此不能
套用 ``assert_handler_smoke`` 的「5xx 一律判红」；同时 ``exclude_substr``
是子串匹配，``/api/v1/ollama/models`` 会连带排除 ``/models/all``，故改为
显式逐条断言（更精确，也把"外部依赖"这件事写在测试里而不是藏在参数里）。

契约口径：外部依赖端点允许 200/502；``/models/all`` 是本地聚合，必须 200
且信封 ``ollama``/``openai`` 稳定。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "ollama"

# 路由数基线（只增不减，与 contract-inventory 同口径）。
MIN_ROUTES = 12

# 依赖外部 ollama 服务的端点：未启动时 502 是设计行为（网关层），非 handler 崩溃。
EXTERNAL_DEPENDENT = (
    "/api/v1/ollama/models",
    "/api/v1/ollama/openai/models",
)


@pytest.mark.anyio
class TestHandlerContract:
    """handler 级契约：可达 + 不崩（外部依赖 502 除外）+ 信封稳定。"""

    @pytest.fixture
    async def client(self):
        ensure_test_schema()
        async with open_contract_client() as ac:
            yield ac

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, f"ollama 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配再下调基线"
        assert get_paths_of(APP_NAME), "ollama 没有任何 GET 路由可供契约探测"

    async def test_models_all_envelope(self, client):
        """/models/all 是本地聚合（不依赖外部服务），信封必须稳定。"""
        resp = await client.get("/api/v1/ollama/models/all")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["ollama", "openai"], app_name=APP_NAME)
        assert isinstance(body["ollama"], list)

    async def test_external_dependent_endpoints_reach_handler(self, client):
        """外部依赖端点：必须打进 handler（非 401/403），允许 200 或 502。

        若这里变成 404/422/5xx（非 502），说明路由签名或 handler 坏了；
        若本机起了 ollama，则应为 200 —— 两种都通过，只挡真正的崩溃。
        """
        for path in EXTERNAL_DEPENDENT:
            resp = await client.get(path)
            assert resp.status_code in (200, 502), (
                f"{path} → {resp.status_code}：既不是 200 也不是 502（ollama 未启动）。"
                "外部依赖端点只允许这两种，其他状态码说明 handler 或路由签名坏了"
            )
