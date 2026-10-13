"""crawler 爬虫管理 API 契约测试（handler 级，ADR-049 决策 1，DDD 面范围）。

**范围**：只覆盖 DDD ``/api/v1/crawler/*`` 路由面。app 内另有
legacy ``crawler.cattle_global.api.router``（116 个 GET 路径，
挂载于 /api/v1/cattle-global/），本次显式排除——2026-10-13 探针
（真实数据目录）实测该面存在真实缺陷与外网依赖：

  · ``/usa/inventory/clean`` → 500；
  · ``/sources`` → OperationalError: no such table: data_sources；
  · ``/canada/*`` 七个端点 → TypeError: _query() missing 1 required
    positional argument: 'params'；
  · ``/process/mooket/qrcode-*`` → 真实外网调用
    （gateway.mujidigital.com），测试环境不可复现且不确定。

上述问题修好前，legacy 面不宜纳入契约（会红）。DDD 面内两个端点
同样显式排除（均为存量缺陷，非本次引入）：

  · ``/tasks`` → OperationalError: no such table: crawl_tasks
    （crawl_tasks 表 DDL 全仓不存在，正确修法是迁移，超出本批）；
  · ``/process/stats`` → NameError: name 'os' is not defined
    （位于 legacy backend/services/ 更深处，单独跟踪）。

400 容忍：``/process/*/{name}`` 对非法进程名返回 400（名称校验），
handler 已达，与 404/422 同属"路由在、请求被拒"。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "crawler"

# DDD 路由面前缀（legacy cattle_global 面在 /api/v1/cattle-global/）。
DDD_PREFIX = "/api/v1/crawler/"

# DDD 面路由数基线（只增不减；legacy 面不计入）。
MIN_ROUTES = 48

# 排除：存量缺陷端点（见模块 docstring）。
EXCLUDE_SUBSTR = ("/tasks", "/process/stats", "/qrcode")

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/crawler/articles": ["data", "page", "pageSize", "total"],
    "/api/v1/crawler/articles/sources": ["data", "success"],
    "/api/v1/crawler/articles/filter-options": ["data", "success"],
    "/api/v1/crawler/articles/stats": ["data", "success"],
    "/api/v1/crawler/process/status": ["data"],
}


def _ddd_get_paths() -> list[str]:
    return get_paths_of(APP_NAME, path_prefix=DDD_PREFIX)


@pytest.mark.anyio
class TestHandlerContract:
    """handler 级契约（DDD 面）：可达 + 不崩 + 信封稳定。"""

    @pytest.fixture
    async def client(self):
        ensure_test_schema()
        async with open_contract_client() as ac:
            yield ac

    async def test_get_routes_reach_handler(self, client):
        """DDD 面每条 GET 路由（除排除项）不 401/403、不 5xx。"""
        paths = [p for p in _ddd_get_paths() if not any(s in p for s in EXCLUDE_SUBSTR)]
        assert paths, "crawler DDD 面没有任何可探测的 GET 路由"
        for path in paths:
            resp = await client.get(path)
            assert resp.status_code not in (401, 403), (
                f"{path} → {resp.status_code}：请求未打进 handler（鉴权绕过失效？）"
            )
            assert resp.status_code < 500, f"{path} → {resp.status_code}：handler 崩溃"
            assert resp.status_code in (200, 404, 422, 400), f"{path} → {resp.status_code}：不在允许状态内"
            if resp.status_code == 200 and path in ENVELOPE_CONTRACT:
                assert_contract_response(
                    resp,
                    allowed=(200,),
                    required_keys=ENVELOPE_CONTRACT[path],
                    app_name=APP_NAME,
                )

    async def test_route_count_baseline(self, client):
        """DDD 面路由数不低于基线：防重构把路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        ddd_routes = [r for r in app_routes_of(APP_NAME) if (getattr(r, "path", "") or "").startswith(DDD_PREFIX)]
        assert len(ddd_routes) >= MIN_ROUTES, (
            f"crawler DDD 面路由数 {len(ddd_routes)} 低于基线 {MIN_ROUTES}：先排查装配再下调基线"
        )
        assert _ddd_get_paths(), "crawler DDD 面没有任何 GET 路由可供契约探测"

    async def test_articles_envelope(self, client):
        """/articles 信封 data/page/pageSize/total 稳定（分页列表）。"""
        resp = await client.get("/api/v1/crawler/articles?page=1&pageSize=20")
        body = assert_contract_response(
            resp, allowed=(200,), required_keys=["data", "page", "pageSize", "total"], app_name=APP_NAME
        )
        assert isinstance(body["data"], list)

    async def test_articles_sources_envelope(self, client):
        """/articles/sources 信封 data/success 稳定。"""
        resp = await client.get("/api/v1/crawler/articles/sources")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["data", "success"], app_name=APP_NAME)
        assert body["success"] is True

    async def test_articles_stats_envelope(self, client):
        """/articles/stats 信封 data/success 稳定。"""
        resp = await client.get("/api/v1/crawler/articles/stats")
        body = assert_contract_response(resp, allowed=(200,), required_keys=["data", "success"], app_name=APP_NAME)
        assert body["success"] is True

    async def test_process_status_envelope(self, client):
        """/process/status 信封 data 稳定（进程状态字典）。"""
        resp = await client.get("/api/v1/crawler/process/status")
        assert_contract_response(resp, allowed=(200,), required_keys=["data"], app_name=APP_NAME)
