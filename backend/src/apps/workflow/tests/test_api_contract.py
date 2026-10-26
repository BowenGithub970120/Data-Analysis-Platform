"""workflow 工作流 API 契约测试（handler 级，ADR-049 决策 1）。

与同目录测试的分工：那些覆盖 domain/nodes/service；本文件经
``open_contract_client`` 以 dev 用户打进 ``/api/v1/workflow``
GET handler，断言可达、不崩、信封稳定。底层为 SQLAlchemy
sync session（SQLite），无需外部打桩。

SSE 端点 ``/run/{run_id}/progress`` 显式排除探测：httpx
``ASGITransport`` 全缓冲响应体，若 run_id 恰好命中真实运行记录，
SSE 流不结束会挂死测试。其装配正确性由路由表保证（出现在
``app.routes`` 即已挂载），流行为由 app 自有测试覆盖。
"""

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    assert_handler_smoke,
    get_paths_of,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

APP_NAME = "workflow"

# 路由数基线（只增不减，与 contract-inventory 同口径：1 router）。
MIN_ROUTES = 18

# 内置节点注册数量下限（ADR-055）：内置节点 38 个模块；下限只作"批量断裂"兜底，
# 因为部分 ML 节点依赖 torch/lightgbm/tensorflow，在缺依赖的环境里本就不该计入。
MIN_REGISTERED_NODES = 25

# 核心节点类型（语义下限）：这些节点不依赖任何 ML 重依赖，必须恒在注册表里。
# 比纯数量断言更强——少装/漏装某个核心节点会立刻暴露。
CORE_NODE_TYPES = frozenset(
    {
        "FactorBuildControl",
        "FactorAnalysisControl",
        "FactorICCalculationControl",
        "StockBacktestControl",
        "FutureBacktestControl",
        "CodeControl",
        "ReadCSVNode",
        "SaveCSVNode",
    }
)

# 信封契约：200 响应必须包含的键。缺键 = schema 漂移，测试红。
ENVELOPE_CONTRACT = {
    "/api/v1/workflow/list": ["code", "data", "message"],
    "/api/v1/workflow/nodes": ["code", "data", "message"],
    "/api/v1/workflow/templates": ["code", "data", "message"],
    "/api/v1/workflow/queue/status": ["code", "data", "message"],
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
        """每条 GET 路由（除 SSE progress）都不 401/403、不 5xx。"""
        results = await assert_handler_smoke(
            client, APP_NAME, envelope_keys=ENVELOPE_CONTRACT, exclude_substr=("/progress",)
        )
        assert results, "workflow 没有任何 GET 路由被探测到"

    async def test_route_count_baseline(self, client):
        """路由数不低于基线：防重构把整个 app 的路由弄丢。"""
        from backend.src.shared.testing.api_contract import app_routes_of

        routes = app_routes_of(APP_NAME)
        assert len(routes) >= MIN_ROUTES, (
            f"workflow 路由数 {len(routes)} 低于基线 {MIN_ROUTES}：先排查装配（/ready 的 routers.failed）再下调基线"
        )
        assert get_paths_of(APP_NAME), "workflow 没有任何 GET 路由可供契约探测"

    async def test_list_envelope(self, client):
        """/list 信封 code/data/message 稳定，data 含 total/items。"""
        resp = await client.get("/api/v1/workflow/list?limit=50&offset=0")
        body = assert_contract_response(
            resp, allowed=(200,), required_keys=["code", "data", "message"], app_name=APP_NAME
        )
        assert body["code"] == 0
        assert set(body["data"]) >= {"total", "items"}

    async def test_nodes_envelope(self, client):
        """/nodes 信封 code/data/message 稳定，data 为节点信息列表。"""
        resp = await client.get("/api/v1/workflow/nodes")
        body = assert_contract_response(
            resp, allowed=(200,), required_keys=["code", "data", "message"], app_name=APP_NAME
        )
        assert body["code"] == 0
        assert isinstance(body["data"], list)

    async def test_nodes_registry_not_empty(self, client):
        """节点注册表必须非空且含核心节点（ADR-055 回归锁）。

        历史故障：内置节点无人 import，注册表恒空 → 端点仍返回 200 + data: []，
        本文件其余断言（只看信封/路由数）全部照绿——即"门禁在跑≠有覆盖"。
        故此处必须断言**数量下限 + 核心节点语义**，否则同一断裂会再次静默通过。
        """
        from backend.src.apps.workflow.infrastructure.engine.work_node_registry import ALL_WORK_NODES

        resp = await client.get("/api/v1/workflow/nodes")
        body = assert_contract_response(
            resp, allowed=(200,), required_keys=["code", "data", "message"], app_name=APP_NAME
        )
        count = len(body["data"])
        assert count >= MIN_REGISTERED_NODES, (
            f"workflow 节点注册表只有 {count} 个（期望 ≥{MIN_REGISTERED_NODES}）："
            "内置节点装配断裂（见 ADR-055），先查 infrastructure/nodes/__init__.py 的显式导入"
        )
        assert len(ALL_WORK_NODES) == count, (
            f"注册表内存数 {len(ALL_WORK_NODES)} 与端点返回 {count} 不一致——端点未读注册表"
        )
        missing = CORE_NODE_TYPES - set(ALL_WORK_NODES)
        assert not missing, f"核心节点类型缺失: {sorted(missing)}（内置节点装配不完整）"

    async def test_templates_envelope(self, client):
        """/templates 信封 code/data/message 稳定。"""
        resp = await client.get("/api/v1/workflow/templates?limit=50&offset=0")
        body = assert_contract_response(
            resp, allowed=(200,), required_keys=["code", "data", "message"], app_name=APP_NAME
        )
        assert body["code"] == 0

    async def test_queue_status_envelope(self, client):
        """/queue/status 信封 code/data/message 稳定，data.user 含并发计数。"""
        resp = await client.get("/api/v1/workflow/queue/status")
        body = assert_contract_response(
            resp, allowed=(200,), required_keys=["code", "data", "message"], app_name=APP_NAME
        )
        assert body["code"] == 0
        assert set(body["data"]["user"]) >= {"running", "queued", "max_concurrent"}
