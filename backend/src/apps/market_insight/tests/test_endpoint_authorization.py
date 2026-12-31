"""market_insight 写端点的鉴权契约（2026-12-31）。

锁三件事：

1. **装饰器能取到真实身份** —— 2026-12-30 实测：这些端点的签名里既无 ``user=Depends(...)``
   也无 ``request: Request``，权限装饰器取不到用户 → 全体 403（功能不可用）。
   现已给端点补 ``request: Request``（见 ``core_data_router`` / ``execution_state_router``）。
2. **无授权角色 → 403，且 detail 指出具体权限码**（鉴权真的在生效，而不是默认放行）。
3. **9 个权限码都在 ``PERM_REGISTRY``** —— key 被删会让装饰器静默变成「未注册 → 默认放行」。
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import PERM_REGISTRY

MI_KEYS = [
    "market_insight:source:upload",
    "market_insight:source:analyze",
    "market_insight:source-config:update",
    "market_insight:runtime-config:save",
    "market_insight:forecast-version:save",
    "market_insight:forecast-version:delete",
    "market_insight:training-status:clear",
    "market_insight:user-state:save",
    "market_insight:user-state:clear",
]


def _client(role: str) -> TestClient:
    app = FastAPI()
    from backend.src.apps.market_insight.api.routers.market_insight_router import router

    app.include_router(router)

    async def fake_user(request: Request):
        request.state.current_user = {"sub": "u1", "role": role, "role_code": role}
        return request.state.current_user

    app.dependency_overrides[get_current_user] = fake_user
    return TestClient(app)


@pytest.mark.parametrize("key", MI_KEYS)
def test_all_market_insight_keys_are_registered(key):
    """权限码必须在 registry 里：未注册的 key 会走「默认放行」分支（静默失去鉴权）。"""
    assert key in PERM_REGISTRY
    assert PERM_REGISTRY[key]["code"] == key


def test_super_user_reaches_handler():
    """R_SUPER 应进入端点（拿到业务错误即可），不能被权限门禁拦在外面。"""
    resp = _client("R_SUPER").delete("/api/market-insight/forecast-versions/does-not-exist")

    assert resp.status_code != 403
    assert resp.status_code != 401


def test_unauthorized_role_gets_403_with_perm_key():
    """无授权角色 → 403，且 detail 指明具体权限码（证明鉴权在生效）。"""
    resp = _client("R_GUEST").delete("/api/market-insight/forecast-versions/does-not-exist")

    assert resp.status_code == 403
    assert "market_insight:forecast-version:delete" in resp.json()["detail"]


def test_execution_state_endpoints_also_reach_handler():
    """execution_state_router 的 3 个端点本就带 current_user 参数 → 同样应可达。"""
    resp = _client("R_SUPER").post("/api/market-insight/training-status/clear")

    assert resp.status_code != 403
    assert resp.status_code != 401
