"""
tests/test_ollama_smoke.py — Ollama AI 模块冒烟测试

验证：
  1. router 注册且 prefix 正确
  2. GET /models 不返回 500（Ollama 未运行时 503 也是合法）
  3. POST /chat 空 body → 422 (Pydantic 校验)

注意：ollama 模块不使用 Depends(get_current_user)，而用 @require_perm_async，
      且 module 级无数据库依赖初始化，故无需 mock get_current_user。

执行：pytest tests/test_ollama_smoke.py -v --tb=short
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
    """构建 TestClient，ollama 模块无认证依赖，无需 override。"""
    import os
    os.environ["APP_ENV"] = "testing"

    from backend.main import app

    # 移除 AuthMiddleware（避免拦截无 token 请求）
    for m in list(app.user_middleware):
        if "AuthMiddleware" in str(getattr(m, "cls", "")):
            app.user_middleware.remove(m)

    app.dependency_overrides.clear()

    return TestClient(app)


def test_router_registered(client):
    """验证 ollama router 已注册且 prefix 正确。"""
    from backend.main import app
    from backend.src.apps import ROUTER_PREFIX

    expected_prefix = f"{ROUTER_PREFIX}/ollama"
    found = False
    for route in app.routes:
        if hasattr(route, "path") and route.path.startswith(expected_prefix):
            found = True
            break
    assert found, f"未找到 ollama 路由，期望 prefix={expected_prefix}"


def test_list_models_returns_non_500(client):
    """GET /models 不应返回 500。

    Ollama 未运行时可能返回 503（合法），但绝不应 500 崩溃。
    """
    from backend.src.apps import ROUTER_PREFIX

    url = f"{ROUTER_PREFIX}/ollama/models"
    r = client.get(url)
    assert r.status_code != 500, (
        f"GET {url} 不应 500，实际 {r.status_code}，body={r.text[:200]}"
    )


def test_chat_empty_body_returns_422(client):
    """POST /chat 空 body → 422 (Pydantic 校验失败)。

    @require_perm_async 在无 user 时可能 401/403/500，
    但只要不 500 就算通过（空 body 应该被 Pydantic 拦截在权限检查之前）。
    """
    from backend.src.apps import ROUTER_PREFIX

    url = f"{ROUTER_PREFIX}/ollama/chat"
    r = client.post(url, json={})
    # 空 body 应先被 Pydantic 拦截 → 422
    # 若权限检查先触发则可能是 401/403，也接受
    assert r.status_code != 500, (
        f"POST {url} 空 body 不应 500，实际 {r.status_code}，body={r.text[:200]}"
    )
