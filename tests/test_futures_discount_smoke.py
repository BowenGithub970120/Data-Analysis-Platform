"""
tests/test_futures_discount_smoke.py — 期货折价模块冒烟测试

验证：
  1. router 注册且 prefix 正确
  2. GET /filter-options?supply_type=期货 不返回 500
  3. POST /calculate 空 body → 422 (Pydantic 校验)

执行：pytest tests/test_futures_discount_smoke.py -v --tb=short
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

    # 移除 AuthMiddleware
    for m in list(app.user_middleware):
        if "AuthMiddleware" in str(getattr(m, "cls", "")):
            app.user_middleware.remove(m)

    app.dependency_overrides.clear()

    app.dependency_overrides[get_current_user] = lambda: {
        "sub": "smoke-test-user",
        "email": "smoke@test.local",
        "role": "r_user",
        "app_metadata": {"role": "r_user"},
    }

    return TestClient(app)


def test_router_registered(client):
    """验证 futures_discount router 已注册且 prefix 正确。"""
    from backend.main import app
    from backend.src.apps import ROUTER_PREFIX

    expected_prefix = f"{ROUTER_PREFIX}/futures-discount"
    found = False
    for route in app.routes:
        if hasattr(route, "path") and route.path.startswith(expected_prefix):
            found = True
            break
    assert found, f"未找到 futures-discount 路由，期望 prefix={expected_prefix}"


def test_filter_options_returns_non_500(client):
    """GET /filter-options?supply_type=期货 不应返回 500。

    模块级 _repository 初始化可能因数据库未就绪而抛异常，
    但接口不应返回 500（应返回 200 + error 字段或至少 4xx）。
    """
    from backend.src.apps import ROUTER_PREFIX

    url = f"{ROUTER_PREFIX}/futures-discount/filter-options"
    r = client.get(url, params={"supply_type": "期货"})
    assert r.status_code != 500, (
        f"GET {url}?supply_type=期货 不应 500，实际 {r.status_code}，body={r.text[:200]}"
    )


def test_calculate_empty_body_returns_422(client):
    """POST /calculate 空 body → 422 (Pydantic 校验失败)。"""
    from backend.src.apps import ROUTER_PREFIX

    url = f"{ROUTER_PREFIX}/futures-discount/calculate"
    r = client.post(url, json={})
    assert r.status_code == 422, (
        f"POST {url} 空 body 应 422，实际 {r.status_code}，body={r.text[:200]}"
    )
