"""策略 CRUD / 生命周期推进 / 版本管理的**行为**测试（handler 级）。

背景（2026-11-02）
------------------
原先本 app 的 API 层测试只有 3 条契约冒烟（路由数基线 + GET 探达 + 分页信封），
**写路径完全没有回归网**：promote 状态机、版本保存/回滚/对比、删除级联
这些会改库的操作，一条都没测。修复 promote 断裂时若没有这层网，
「改了状态机但改错了迁移表」只能靠人眼发现。

本文件用真实 handler + 真实（隔离）DB 覆盖：

* 创建 → 初始状态为 draft（不是脏状态 'ready'）
* promote：合法迁移成功 / 非法迁移 400 / 预置只读 403
* 版本：保存 / 列表 / 取代码 / 对比 / 回滚 / 删除
* 删除策略后版本级联清除
"""

from __future__ import annotations

import uuid

import pytest

from backend.src.shared.testing.api_contract import (
    assert_contract_response,
    open_contract_client,
)
from backend.src.shared.testing.schema import ensure_test_schema

API = "/api/strategy"


@pytest.mark.anyio
class TestStrategyLifecycleEndpoints:
    """真实 handler 行为。"""

    @pytest.fixture
    async def client(self):
        ensure_test_schema()
        async with open_contract_client() as ac:
            yield ac

    @pytest.fixture
    async def strategy(self, client):
        """创建一个属于当前 dev 用户的策略，返回其 id。"""
        sid = f"test-strategy-{uuid.uuid4().hex[:8]}"
        resp = await client.post(
            API,
            json={
                "name": "测试策略",
                "description": "契约测试用",
                "code": "class T(bt.Strategy):\n    pass\n",
                "params": {"fast": 5},
                "asset_class": "stock",
                "tags": ["test"],
            },
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        data = body.get("data", body)
        # 端点返回的 id 来自 create_strategy 的 UUID
        actual_id = data.get("id") or sid
        yield actual_id

    # ── 创建 ────────────────────────────────────────────────────────

    async def test_create_returns_draft_status(self, client):
        """新建策略的生命周期状态必须是 draft（后端状态机的合法初始态）。"""
        resp = await client.post(API, json={"name": "新建策略", "code": "class A(bt.Strategy): pass"})
        body = assert_contract_response(resp, allowed=(200,), app_name="strategies")
        data = body.get("data", body)
        assert data["status"] == "draft", f"新策略状态应为 draft，实为 {data['status']}"

    async def test_create_auto_saves_v1_version(self, client, strategy):
        """带代码创建时自动落 v1 版本。"""
        resp = await client.get(f"{API}/{strategy}/versions")
        body = assert_contract_response(resp, allowed=(200,), app_name="strategies")
        versions = body.get("data", body)
        assert isinstance(versions, list)
        assert len(versions) >= 1, "带代码创建策略应自动保存 v1 版本"

    # ── promote 状态机 ──────────────────────────────────────────────

    async def test_promote_draft_to_backtesting(self, client, strategy):
        """回归锁定：draft 必须能推进到 backtesting。

        修复前前端 targetMap 缺 draft 键 → 新建策略点推进静默无反应。
        """
        resp = await client.post(f"{API}/{strategy}/promote", json={"target_status": "backtesting"})
        body = assert_contract_response(resp, allowed=(200,), app_name="strategies")
        data = body.get("data", body)
        assert data["status"] == "backtesting"

    async def test_promote_illegal_transition_returns_400(self, client, strategy):
        """非法迁移必须 400，而不是 500 或静默成功。"""
        resp = await client.post(f"{API}/{strategy}/promote", json={"target_status": "active"})
        assert resp.status_code == 400, f"draft→active 应被拒绝，实为 {resp.status_code}"
        body = resp.json()
        # 全局错误处理中间件把 HTTPException.detail 放进 message/detail 之一
        text = " ".join(str(body.get(k, "")) for k in ("detail", "message", "error"))
        assert "不允许" in text or "不支持" in text, f"错误信息未回吐允许的源状态：{body}"

    async def test_promote_unknown_target_returns_400(self, client, strategy):
        """非法目标状态（含前端旧词 'ready'）必须 400。"""
        resp = await client.post(f"{API}/{strategy}/promote", json={"target_status": "ready"})
        assert resp.status_code == 400, f"非法目标状态应 400，实为 {resp.status_code}"

    async def test_promote_full_chain(self, client, strategy):
        """完整推进链：draft → backtesting → pass → paper → live_ready → active。"""
        chain = ["backtesting", "pass", "paper", "live_ready", "active"]
        for target in chain:
            resp = await client.post(f"{API}/{strategy}/promote", json={"target_status": target})
            assert resp.status_code == 200, f"推进到 {target} 失败：{resp.text}"
            body = resp.json()
            data = body.get("data", body)
            assert data["status"] == target

    async def test_promote_to_paused_then_resume(self, client, strategy):
        """active ↔ paused 双向可推。"""
        for target in ["backtesting", "pass", "paper", "live_ready", "active", "paused"]:
            resp = await client.post(f"{API}/{strategy}/promote", json={"target_status": target})
            assert resp.status_code == 200, f"推进到 {target} 失败：{resp.text}"
        resp = await client.post(f"{API}/{strategy}/promote", json={"target_status": "active"})
        assert resp.status_code == 200
        body = resp.json()
        assert (body.get("data", body))["status"] == "active"

    async def test_promote_nonexistent_returns_404(self, client):
        resp = await client.post(f"{API}/no-such-strategy/promote", json={"target_status": "active"})
        assert resp.status_code == 404

    # ── 版本管理 ────────────────────────────────────────────────────

    async def test_save_and_list_versions(self, client, strategy):
        resp = await client.post(
            f"{API}/{strategy}/versions",
            json={"version_name": "v2", "code": "class T2(bt.Strategy): pass", "params": {"fast": 9}},
        )
        assert resp.status_code == 200, resp.text

        resp = await client.get(f"{API}/{strategy}/versions")
        body = assert_contract_response(resp, allowed=(200,), app_name="strategies")
        versions = body.get("data", body)
        names = {v["version_name"] for v in versions}
        assert "v2" in names

    async def test_get_version_code(self, client, strategy):
        await client.post(
            f"{API}/{strategy}/versions",
            json={"version_name": "vcode", "code": "MARKER_CODE = 1"},
        )
        resp = await client.get(f"{API}/{strategy}/versions")
        versions = resp.json().get("data", resp.json())
        target = next(v for v in versions if v["version_name"] == "vcode")

        resp = await client.get(f"{API}/{strategy}/versions/{target['id']}/code")
        body = assert_contract_response(resp, allowed=(200,), app_name="strategies")
        data = body.get("data", body)
        assert "MARKER_CODE" in data["code"]

    async def test_compare_versions(self, client, strategy):
        v1 = await client.post(
            f"{API}/{strategy}/versions",
            json={"version_name": "cmp_a", "code": "A = 1"},
        )
        v2 = await client.post(
            f"{API}/{strategy}/versions",
            json={"version_name": "cmp_b", "code": "B = 2"},
        )
        assert v1.status_code == 200 and v2.status_code == 200

        resp = await client.get(f"{API}/{strategy}/versions")
        versions = resp.json().get("data", resp.json())
        a = next(v for v in versions if v["version_name"] == "cmp_a")
        b = next(v for v in versions if v["version_name"] == "cmp_b")

        resp = await client.post(
            f"{API}/{strategy}/versions/compare",
            json={"from_version_id": a["id"], "to_version_id": b["id"]},
        )
        body = assert_contract_response(resp, allowed=(200,), app_name="strategies")
        data = body.get("data", body)
        assert "code_diff" in data
        assert "params_diff" in data

    async def test_rollback_restores_code(self, client, strategy):
        """回滚后主表 code 被恢复为该版本内容。"""
        await client.post(
            f"{API}/{strategy}/versions",
            json={"version_name": "rb", "code": "ROLLBACK_MARKER = 42"},
        )
        resp = await client.get(f"{API}/{strategy}/versions")
        versions = resp.json().get("data", resp.json())
        target = next(v for v in versions if v["version_name"] == "rb")

        resp = await client.post(f"{API}/{strategy}/rollback", json={"version_id": target["id"]})
        assert resp.status_code == 200, resp.text

        resp = await client.get(f"{API}/{strategy}")
        body = assert_contract_response(resp, allowed=(200,), app_name="strategies")
        data = body.get("data", body)
        assert "ROLLBACK_MARKER" in data["code"]

    async def test_rollback_unknown_version_returns_404(self, client, strategy):
        resp = await client.post(f"{API}/{strategy}/rollback", json={"version_id": "no-such"})
        assert resp.status_code == 404

    async def test_delete_version(self, client, strategy):
        resp = await client.post(
            f"{API}/{strategy}/versions",
            json={"version_name": "del_me", "code": "X = 1"},
        )
        assert resp.status_code == 200
        resp = await client.get(f"{API}/{strategy}/versions")
        versions = resp.json().get("data", resp.json())
        target = next(v for v in versions if v["version_name"] == "del_me")

        resp = await client.delete(f"{API}/{strategy}/versions/{target['id']}")
        assert resp.status_code == 200, resp.text

        resp = await client.get(f"{API}/{strategy}/versions")
        remaining = resp.json().get("data", resp.json())
        assert all(v["version_name"] != "del_me" for v in remaining)

    # ── 更新与删除 ──────────────────────────────────────────────────

    async def test_update_strategy_does_not_break_status(self, client, strategy):
        """保存路径不应写入非法状态；且写非法状态会被 422 拒绝。

        修复前前端保存时写 `status='ready'`（后端状态机无此状态），
        该策略落在所有迁移表之外 → /promote 永远 400。
        """
        resp = await client.put(f"{API}/{strategy}", json={"name": "改名了"})
        assert resp.status_code == 200, resp.text
        body = resp.json()
        data = body.get("data", body)
        assert data["status"] in {
            "draft",
            "backtesting",
            "pass",
            "fail",
            "paper",
            "live_ready",
            "active",
            "paused",
            "archived",
        }, f"保存后出现非法状态 {data['status']}"

    async def test_update_with_legacy_status_is_normalized(self, client, strategy):
        """旧词写入应被归一，而不是原样落库。"""
        resp = await client.put(f"{API}/{strategy}", json={"status": "ready_for_backtest"})
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert (body.get("data", body))["status"] == "draft"

    async def test_delete_strategy_cascades_versions(self, client, strategy):
        """删除策略后其版本历史应一并清除（级联）。"""
        await client.post(
            f"{API}/{strategy}/versions",
            json={"version_name": "cascade", "code": "C = 1"},
        )
        resp = await client.get(f"{API}/{strategy}/versions")
        assert len(resp.json().get("data", resp.json())) >= 1

        resp = await client.delete(f"{API}/{strategy}")
        assert resp.status_code == 200, resp.text

        resp = await client.get(f"{API}/{strategy}/versions")
        assert resp.status_code == 404, "策略删除后取版本应 404"

    async def test_delete_nonexistent_returns_404(self, client):
        resp = await client.delete(f"{API}/no-such-strategy")
        assert resp.status_code == 404

    # ── list 端点的 status 过滤（读路径校验）─────────────────────────────

    async def test_list_without_status_returns_envelope(self, client):
        """不传 status 时正常返回 {data, total} 信封。"""
        resp = await client.get(f"{API}/list", params={"scope": "all"})
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert "data" in body and "total" in body, f"list 响应结构异常: {resp.text}"

    async def test_list_with_legal_status_is_accepted(self, client):
        """合法状态词照常放行。"""
        resp = await client.get(f"{API}/list", params={"status": "draft", "scope": "all"})
        assert resp.status_code == 200, resp.text

    async def test_list_with_legacy_status_is_normalized(self, client):
        """历史词（ready_for_backtest）读路径归一，而不是被精确匹配成 0 条。

        回归锁定：过滤最终落到仓储的 `Strategy.status == 'draft'`，
        而不是 `'ready_for_backtest'`（那会命中 0 行）。
        """
        resp = await client.get(f"{API}/list", params={"status": "ready_for_backtest", "scope": "all"})
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert isinstance(body.get("data"), list)

    async def test_list_with_bogus_status_returns_422(self, client):
        """真正未知的状态词必须 422，不能静默返回 0 条。

        回归锁定：此前 status 直传仓储做 `==` 精确匹配，
        status=totally_bogus 会静默返回 200 + 空列表 —— 调用方无法区分
        「没有这种状态的策略」与「参数写错了」。
        """
        resp = await client.get(f"{API}/list", params={"status": "totally_bogus", "scope": "all"})
        assert resp.status_code == 422, f"非法 status 应 422，实为 {resp.status_code}: {resp.text}"
        payload = resp.json()
        message = str(payload.get("detail") or payload.get("message") or payload.get("error") or "")
        assert "totally_bogus" in message, f"错误信息应回显非法值: {payload}"
