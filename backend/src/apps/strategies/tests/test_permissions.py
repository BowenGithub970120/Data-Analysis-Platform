"""策略域写端点的权限门控测试（2026-11-02）

背景
----
``/api/strategy/*`` 的 8 个写端点此前**没有任何权限装饰器** —— 任何登录用户
都能创建/改/删策略、推生命周期、动版本历史。2026-11-02 起全部挂上
``@require_perm_async``，权限码与前端按钮权限表同名（``quant-analysis:strategy:*``）。

本文件锁住三件事：

1. **判定链本身**：角色码能从 IAM 域实际产出位置（``app_metadata.iam_roles``）
   读出来；super / 管理员 / 普通用户 / 未登录四种身份的结果确定。
2. **端点级**：请求真的打到策略路由时，四种身份分别拿到什么状态码。
3. **前后端同源**：装饰器用的权限码都已在 ``PERM_REGISTRY`` 注册，
   且与前端 ``config-quant.ts`` 的按钮码一致（否则授权数据落地也匹配不上）。

⚠️ 端点级测试用**独立最小 app**（不挂 AuthMiddleware），由测试自己的中间件
注入 ``request.state.current_user`` —— 这是唯一能稳定控制「用户是谁」的方式：
走 AuthMiddleware 的 dev 豁免会恒定注入 R_SUPER，测不出普通用户被拦的效果。
``get_current_user`` 依赖会优先复用 ``request.state.current_user``，因此
依赖注入与装饰器读到的是同一个用户对象。
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from backend.src.shared.core.permissions import (
    PERM_REGISTRY,
    PERM_ROLE_GRANTS,
    _collect_role_codes,
    _is_super,
    check_perm_or_raise,
)

STRATEGY_PERMS = {
    "quant-analysis:strategy:add",
    "quant-analysis:strategy:edit",
    "quant-analysis:strategy:delete",
    "quant-analysis:strategy:save",
    "quant-analysis:strategy:version",
}


# ── 1. 角色码提取 ─────────────────────────────────────────────────────────────


class TestRoleCodeExtraction:
    def test_none_user(self):
        assert _collect_role_codes(None) == set()

    def test_top_level_role(self):
        assert _collect_role_codes({"role": "R_ADMIN"}) == {"R_ADMIN"}

    def test_top_level_role_code_alias(self):
        assert _collect_role_codes({"role_code": "r_admin"}) == {"R_ADMIN"}

    def test_app_metadata_role(self):
        assert _collect_role_codes({"app_metadata": {"role": "R_SUPER"}}) == {"R_SUPER"}

    def test_app_metadata_iam_roles_list(self):
        """IAM 域自签 token 的实际产出位置（app_metadata.iam_roles 是列表）"""
        user = {"app_metadata": {"iam_roles": ["R_ADMIN", "R_USER"]}}
        assert _collect_role_codes(user) == {"R_ADMIN", "R_USER"}

    def test_app_metadata_iam_roles_string(self):
        assert _collect_role_codes({"app_metadata": {"iam_roles": "R_ADMIN"}}) == {"R_ADMIN"}

    def test_multiple_sources_merged(self):
        user = {"role": "R_USER", "app_metadata": {"role": "R_ADMIN", "iam_roles": ["R_SUPER"]}}
        assert _collect_role_codes(user) == {"R_USER", "R_ADMIN", "R_SUPER"}

    def test_object_attributes(self):
        class U:
            role_code = "R_ADMIN"

        assert _collect_role_codes(U()) == {"R_ADMIN"}

    def test_super_detected_from_iam_roles(self):
        """多角色场景下，只要有一个是 super 就应放行"""
        assert _is_super({"app_metadata": {"iam_roles": ["R_USER", "R_SUPER"]}}) is True
        assert _is_super({"app_metadata": {"iam_roles": ["R_USER"]}}) is False


# ── 2. 判定链 ────────────────────────────────────────────────────────────────


class TestCheckPerm:
    def test_super_allowed(self):
        """R_SUPER 恒放行"""
        check_perm_or_raise({"role": "R_SUPER"}, "quant-analysis:strategy:add")

    def test_admin_allowed_by_static_baseline(self):
        """R_ADMIN 走代码内角色基线（授权数据未接通时的确定性下限）"""
        check_perm_or_raise({"app_metadata": {"iam_roles": ["R_ADMIN"]}}, "quant-analysis:strategy:add")

    def test_regular_user_denied(self):
        """R_USER 无策略写权限 → 403"""
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc:
            check_perm_or_raise({"app_metadata": {"iam_roles": ["R_USER"]}}, "quant-analysis:strategy:add")
        assert exc.value.status_code == 403

    def test_anonymous_denied(self):
        """无角色信息 → 403"""
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc:
            check_perm_or_raise(None, "quant-analysis:strategy:add")
        assert exc.value.status_code == 403

    def test_unregistered_perm_allowed_by_default(self):
        """未注册的 perm_key 走「默认放行 + warn」（Q2 决策，与文档一致）"""
        check_perm_or_raise({"role": "R_USER"}, "not:registered:perm")

    def test_supabase_grant_allows_regular_user(self, monkeypatch):
        """Supabase 授权数据命中时，即使 R_USER 也放行（数据是加法，不是收窄）"""
        from backend.src.shared.core import permissions as perm_mod

        monkeypatch.setattr(
            perm_mod,
            "fetch_user_button_perms_sync",
            lambda role_code: {"quant-analysis:strategy:add"} if role_code == "R_USER" else set(),
        )
        check_perm_or_raise({"app_metadata": {"iam_roles": ["R_USER"]}}, "quant-analysis:strategy:add")


# ── 3. 端点级（真打策略路由）──────────────────────────────────────────────────


def _make_client(role_codes: list[str], service_override) -> AsyncClient:
    """构造一个只挂策略路由的最小 app，并按给定角色注入 current_user。"""
    from backend.src.apps.strategies.api.strategy_router import router

    app = FastAPI()

    @app.middleware("http")
    async def _inject_user(request, call_next):
        request.state.current_user = {
            "sub": "u-1",
            "email": "u@example.com",
            "role": role_codes[0] if role_codes else "authenticated",
            "app_metadata": {"iam_roles": role_codes},
        }
        request.state.user_id = "u-1"
        return await call_next(request)

    app.include_router(router)
    app.dependency_overrides[service_override[0]] = service_override[1]
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1")


@pytest.fixture
def fake_service():
    """替换 StrategyService：写端点不落库，只回一个固定信封。"""

    class _FakeService:
        def list_strategies(self, user_id, status=None, asset_class=None, limit=50, offset=0, scope="mine"):
            return {"data": [], "total": 0}

        def create_strategy(self, user_id, body):
            return {"data": {"id": "s-new", "name": body.name}}

        def update_strategy(self, sid, user_id, body):
            return {"data": {"id": sid}}

        def delete_strategy(self, sid, user_id):
            return {"data": {"deleted": True, "id": sid}}

        def promote_strategy(self, sid, user_id, body):
            return {"data": {"id": sid, "status": body.target_status}}

        def save_version(self, sid, user_id, body):
            return {"data": {"saved": True, "version_name": body.version_name}}

        def rollback_version(self, sid, user_id, body):
            return {"data": {"rolled_back": True}}

        def delete_version(self, sid, vid, user_id):
            return {"data": {"deleted": True, "id": vid}}

        def compare_versions(self, sid, user_id, body):
            return {"data": {"changed_lines": 0}}

    return _FakeService()


@pytest.fixture
def service_override(fake_service):
    from backend.src.apps.strategies.infrastructure.strategy_service import get_strategy_service

    return (get_strategy_service, lambda: fake_service)


WRITE_CASES = [
    (
        "POST",
        "/api/strategy",
        {"name": "x", "description": "", "code": "", "params": {}, "asset_class": "stock", "tags": []},
    ),
    ("PUT", "/api/strategy/s-1", {"name": "x"}),
    ("DELETE", "/api/strategy/s-1", None),
    ("POST", "/api/strategy/s-1/promote", {"target_status": "backtesting"}),
    (
        "POST",
        "/api/strategy/s-1/versions",
        {"version_name": "v2", "code": "", "params": {}, "summary": "", "set_as_default": False},
    ),
    ("POST", "/api/strategy/s-1/rollback", {"version_id": "v1"}),
    ("DELETE", "/api/strategy/s-1/versions/v1", None),
    ("POST", "/api/strategy/s-1/versions/compare", {"from_version_id": "v1", "to_version_id": "v2"}),
]


@pytest.mark.parametrize("method,path,body", WRITE_CASES)
@pytest.mark.anyio
async def test_super_admin_can_write(method, path, body, service_override):
    async with _make_client(["R_SUPER"], service_override) as client:
        resp = await client.request(method, path, json=body)
    assert resp.status_code == 200, f"R_SUPER 应可写 {method} {path}，实际 {resp.status_code}"


@pytest.mark.parametrize("method,path,body", WRITE_CASES)
@pytest.mark.anyio
async def test_admin_can_write(method, path, body, service_override):
    """R_ADMIN 走角色基线 → 放行（授权数据未接通也不锁死功能）"""
    async with _make_client(["R_ADMIN"], service_override) as client:
        resp = await client.request(method, path, json=body)
    assert resp.status_code == 200, f"R_ADMIN 应可写 {method} {path}，实际 {resp.status_code}"


@pytest.mark.parametrize("method,path,body", WRITE_CASES)
@pytest.mark.anyio
async def test_regular_user_is_forbidden(method, path, body, service_override):
    """R_USER 无策略写权限 → 403（这正是本次治理要达成的效果）"""
    async with _make_client(["R_USER"], service_override) as client:
        resp = await client.request(method, path, json=body)
    assert resp.status_code == 403, f"R_USER 应被拒 {method} {path}，实际 {resp.status_code}"


@pytest.mark.anyio
async def test_read_endpoints_are_not_gated(service_override):
    """读端点不受写权限约束（策略列表任何登录用户可读）"""
    async with _make_client(["R_USER"], service_override) as client:
        resp = await client.get("/api/strategy/list")
    assert resp.status_code != 403, "读端点不应被写权限拦截"


# ── 4. 前后端同源 ────────────────────────────────────────────────────────────


class TestPermCodeConsistency:
    def test_strategy_perms_registered(self):
        """装饰器用到的权限码必须已注册（否则走「默认放行」= 形同没挂）"""
        for perm in STRATEGY_PERMS:
            assert perm in PERM_REGISTRY, f"{perm} 未注册到 PERM_REGISTRY"

    def test_perm_codes_match_frontend_config(self):
        """后端权限码必须与前端按钮权限表同名（授权数据写入的是 button_key）"""
        from backend.src.shared.core.paths import PROJECT_ROOT

        cfg = PROJECT_ROOT / "src" / "config" / "modules" / "button-permissions" / "config-quant.ts"
        text = cfg.read_text(encoding="utf-8")
        for perm in STRATEGY_PERMS:
            assert f"'{perm}'" in text, f"前端按钮权限表缺少 {perm}"

    def test_admin_baseline_covers_all_strategy_perms(self):
        """角色基线必须覆盖策略域全部写权限码"""
        assert PERM_ROLE_GRANTS["R_ADMIN"] >= STRATEGY_PERMS

    def test_regular_user_not_in_baseline(self):
        """普通用户不得出现在角色基线里"""
        assert "R_USER" not in PERM_ROLE_GRANTS
