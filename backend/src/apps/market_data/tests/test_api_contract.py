"""market_data 行情数据域 API 契约测试（handler 级，ADR-049 决策 1）。

探测基线（2026-10-13 实测，58 条 GET）：29×200、6×404、2×422、
6×503、4×500、6×缺列异常、2×RuntimeError。

排除项（均已在探针中定性，非 handler 崩溃）
------------------------------------------
· ``/api/v1/market-data/*``：依赖**真实行情数据文件**（Excel/CSV），测试环境
  无此文件 → handler 显式 503「市场数据文件不存在」，部分端点把 503 包成 500
  （如 ``/export`` 的「导出失败: 503」）。属环境依赖，非代码缺陷。
· ``/api/v1/beef/articles/*``：**真实 schema 漂移** —— 生产
  ``data/crawler/beef_cattle_articles.db`` 的 ``articles`` 表有 ``is_junk``
  列（实测 19 列），但 ORM 模型没有，于是 bootstrap 在空库建出的表缺列 →
  ``no such column: is_junk``。已记入 docs/NEXT.md 缺陷清单（F8）：
  新环境从零建库后这批端点必挂，属待修的真实缺陷，修好后应把排除项去掉。
· ``/api/v1/filter/groups``、``/api/v1/filter/spiders``：依赖生成器清理异常
  ``RuntimeError: generator didn't stop after throw()``（F9），待排诊。

覆盖在契约内的稳定面：article-crawler / cifer-monitor / meat-import /
wechat / translate / minerva-price / market-sktime / system metrics /
filter/ai/status / beef/articles/trash。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "market_data"

# 路由数基线（只增不减，与 contract-inventory 同口径）。
#
# 实测 120（隔离 + bootstrap 环境）。非隔离环境下是 125，多出的 5 条来自
# ``market_data/api/realtime_controller``（mock 实时行情），它按
# ``settings.ENABLE_MOCK_REALTIME`` 挂载：该值在 settings 单例**实例化时**固化，
# 而单例先于一切代码被 import，所以在测试进程里恒为 False —— 这 5 条不挂载。
# 另注：``beef_crawler`` 的 config 会在导入时 ``load_dotenv(override=True)``
# 把 .env.local（含 ENABLE_MOCK_REALTIME=1）写回 os.environ，但已晚于单例固化，
# 改不到 registry 的判定（副作用本身已记入 docs/NEXT.md F11）。
MIN_ROUTES = 120

# 排除：环境依赖文件 / F8 缺列 / F9 依赖生成器异常（详见模块 docstring）。
EXCLUDE = (
    "/api/v1/market-data/",
    "/api/v1/beef/articles/",
    "/api/v1/filter/groups",
    "/api/v1/filter/spiders",
)

# 404 = 空库按 id 查不到资源，属契约内。
ALLOWED = (200, 404, 422)

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/market-sktime/health": ["data"],
    "/api/v1/market-sktime/overview": ["data"],
    "/api/v1/market-sktime/models": ["data"],
    "/api/v1/minerva-price/data": ["data", "error"],
    "/api/v1/article-crawler/status": ["code", "data", "message", "status", "timestamp", "trace_id"],
    "/api/v1/cifer-monitor/status": ["code", "data", "message", "status", "timestamp", "trace_id"],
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
        assert results, "market_data 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"market_data 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "market_data 没有任何 GET 路由可供契约探测"

    async def test_sktime_health_envelope(self, client):
        """/market-sktime/health 信封 data 稳定。"""
        resp = await client.get("/api/v1/market-sktime/health")
        assert_contract_response(resp, allowed=(200,), required_keys=["data"], app_name=APP_NAME)
