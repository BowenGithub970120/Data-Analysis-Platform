"""macro_analysis 宏观预测 API 契约测试（handler 级，ADR-049 决策 1）。

GET 面统一 ``{data, error}`` 信封（handler 内部异常捕获进 error，
不 500）。两个端点显式排除探测：

  · ``/report`` —— SARIMAX 网格搜索（96 参数组合）同步执行，
    阻塞事件循环，httpx 客户端超时无法中断（实测挂死探针）；
  · ``/download-template`` —— 返回 xlsx 二进制，非 JSON，
    冒烟探状态即可（200），无信封可断。

两个排除项的装配正确性由路由表保证，行为由 app 自有测试覆盖。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "macro_analysis"

# 路由数基线（只增不减，与 contract-inventory 同口径：1 router）。
MIN_ROUTES = 9

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/macro-analysis/data-status": ["data", "error"],
    "/api/v1/macro-analysis/cached-result": ["data", "error"],
    "/api/v1/macro-analysis/source-config": ["data", "error"],
    "/api/v1/macro-analysis/available-columns": ["data", "error"],
    "/api/v1/macro-analysis/runtime-config": ["data", "error"],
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
        """每条 GET 路由（除 /report CPU 端点）都不 401/403、不 5xx。"""
        results = await assert_handler_smoke(
            client, APP_NAME, envelope_keys=ENVELOPE_CONTRACT, exclude_substr=("/report",)
        )
        assert results, "macro_analysis 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"macro_analysis 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "macro_analysis 没有任何 GET 路由可供契约探测"

    async def test_data_status_envelope(self, client):
        """/data-status 信封 data/error 稳定。"""
        resp = await client.get("/api/v1/macro-analysis/data-status")
        assert_contract_response(resp, allowed=(200,), required_keys=["data", "error"], app_name=APP_NAME)

    async def test_source_config_envelope(self, client):
        """/source-config 信封 data/error 稳定。"""
        resp = await client.get("/api/v1/macro-analysis/source-config")
        assert_contract_response(resp, allowed=(200,), required_keys=["data", "error"], app_name=APP_NAME)

    async def test_runtime_config_envelope(self, client):
        """/runtime-config 信封 data/error 稳定。"""
        resp = await client.get("/api/v1/macro-analysis/runtime-config")
        assert_contract_response(resp, allowed=(200,), required_keys=["data", "error"], app_name=APP_NAME)

    async def test_download_template_ok(self, client):
        """/download-template 返回 200 且为 xlsx 内容类型（FileResponse）。"""
        resp = await client.get("/api/v1/macro-analysis/download-template")
        assert resp.status_code == 200, f"download-template 期望 200，实际 {resp.status_code}"
        assert "spreadsheet" in resp.headers.get("content-type", ""), (
            f"download-template 内容类型漂移：{resp.headers.get('content-type')}"
        )
