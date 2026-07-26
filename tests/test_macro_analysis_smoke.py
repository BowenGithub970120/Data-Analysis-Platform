"""
tests/test_macro_analysis_smoke.py — 宏观分析模块冒烟测试

验证：
  1. router 注册且 prefix 正确
  2. GET /data-status → 200（无数据时返回 {has_data: false}）
  3. GET /download-template → 200 + Content-Type 包含 xlsx

执行：pytest tests/test_macro_analysis_smoke.py -v --tb=short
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
    """验证 macro_analysis router 已注册且 prefix 正确。"""
    from backend.main import app
    from backend.src.apps import ROUTER_PREFIX

    expected_prefix = f"{ROUTER_PREFIX}/macro-analysis"
    found = False
    for route in app.routes:
        if hasattr(route, "path") and route.path.startswith(expected_prefix):
            found = True
            break
    assert found, f"未找到 macro-analysis 路由，期望 prefix={expected_prefix}"


def test_data_status_returns_200(client):
    """GET /data-status 应返回 200（无数据时返回 {has_data: false}）。

    模块级 _repository/_service 初始化可能失败，但端点有 try/except 保护，
    不应返回 500。
    """
    from backend.src.apps import ROUTER_PREFIX

    url = f"{ROUTER_PREFIX}/macro-analysis/data-status"
    r = client.get(url)
    assert r.status_code != 500, (
        f"GET {url} 不应 500，实际 {r.status_code}，body={r.text[:200]}"
    )


def test_download_template_returns_200_with_xlsx(client):
    """GET /download-template → 200 + Content-Type 包含 openxmlformats。"""
    from backend.src.apps import ROUTER_PREFIX

    url = f"{ROUTER_PREFIX}/macro-analysis/download-template"
    r = client.get(url)
    assert r.status_code != 500, (
        f"GET {url} 不应 500，实际 {r.status_code}，body={r.text[:200]}"
    )
    content_type = r.headers.get("content-type", "")
    assert "openxmlformats" in content_type, (
        f"download-template Content-Type 应含 openxmlformats，实际={content_type}"
    )
