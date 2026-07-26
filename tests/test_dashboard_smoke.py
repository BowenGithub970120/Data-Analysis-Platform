"""
tests/test_dashboard_smoke.py — 仪表盘模块冒烟测试

验证：
  1. router 注册且 prefix 正确
  2. GET /overview 不返回 500

执行：pytest tests/test_dashboard_smoke.py -v --tb=short
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# ── 路径设置 ──
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_BACKEND = _PROJECT_ROOT / "backend"
_SRC = _PROJECT_ROOT / "src"
for _p in (str(_PROJECT_ROOT), str(_BACKEND), str(_SRC)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


@pytest.fixture
def client():
    """构建 TestClient，mock 掉 get_current_user 认证依赖。"""
    import os
    os.environ["APP_ENV"] = "testing"

    from backend.core.auth import get_current_user
    from backend.main import app

    # 移除 AuthMiddleware（避免短路依赖注入）
    for m in list(app.user_middleware):
        if "AuthMiddleware" in str(getattr(m, "cls", "")):
            app.user_middleware.remove(m)

    app.dependency_overrides.clear()

    # 注入假用户（模拟已登录的普通用户）
    app.dependency_overrides[get_current_user] = lambda: {
        "sub": "smoke-test-user",
        "email": "smoke@test.local",
        "role": "r_user",
        "app_metadata": {"role": "r_user"},
    }

    return TestClient(app)


def test_router_registered(client):
    """验证 dashboard router 已注册且 prefix 正确。"""
    from backend.main import app
    from backend.src.apps import ROUTER_PREFIX

    expected_prefix = f"{ROUTER_PREFIX}/quant/dashboard"
    found = False
    for route in app.routes:
        if hasattr(route, "path") and route.path.startswith(expected_prefix):
            found = True
            break
    assert found, f"未找到 dashboard 路由，期望 prefix={expected_prefix}"


def test_overview_returns_non_500(client):
    """GET /overview 不应返回 500（认证绕过后应正常响应）。"""
    from backend.src.apps import ROUTER_PREFIX

    url = f"{ROUTER_PREFIX}/quant/dashboard/overview"
    r = client.get(url)
    assert r.status_code != 500, (
        f"GET {url} 不应 500，实际 {r.status_code}，body={r.text[:200]}"
    )
