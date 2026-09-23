"""幂等中间件单元测试 — backend/core/middleware/idempotency.py"""

from __future__ import annotations

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from backend.src.shared.core.middleware.idempotency import IdempotencyMiddleware


@pytest.fixture
def counter_app():
    """每次调用计数 +1 的写接口，用于区分"真执行"与"缓存重放"。"""
    app = FastAPI()
    app.add_middleware(IdempotencyMiddleware)
    state = {"n": 0}

    @app.post("/orders")
    async def create_order(request: Request):
        state["n"] += 1
        return {"seq": state["n"]}

    @app.delete("/orders/1")
    async def delete_order():
        state["n"] += 1
        return {"seq": state["n"], "deleted": True}

    return app, state


def test_replay_returns_cached_response(counter_app):
    app, state = counter_app
    client = TestClient(app)

    r1 = client.post("/orders", json={"a": 1}, headers={"X-Idempotency-Key": "key-1"})
    r2 = client.post("/orders", json={"a": 1}, headers={"X-Idempotency-Key": "key-1"})

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json() == r2.json()  # 重放返回首次响应
    assert r2.headers.get("X-Idempotency-Replayed") == "true"
    assert state["n"] == 1  # 只执行了一次


def test_different_keys_execute_separately(counter_app):
    app, state = counter_app
    client = TestClient(app)

    client.post("/orders", json={}, headers={"X-Idempotency-Key": "k-a"})
    client.post("/orders", json={}, headers={"X-Idempotency-Key": "k-b"})
    assert state["n"] == 2


def test_no_key_passes_through(counter_app):
    app, state = counter_app
    client = TestClient(app)

    client.post("/orders", json={})
    client.post("/orders", json={})
    assert state["n"] == 2  # 无幂等头 → 不拦截、不缓存


def test_get_requests_ignored(counter_app):
    app, _ = counter_app
    client = TestClient(app)
    # GET 不在幂等方法集合内，带 key 也不缓存（此处仅验证 404 时中间件不崩）
    r = client.get("/orders", headers={"X-Idempotency-Key": "k"})
    assert r.status_code in (404, 405)


def test_delete_method_idempotent(counter_app):
    app, state = counter_app
    client = TestClient(app)

    r1 = client.delete("/orders/1", headers={"X-Idempotency-Key": "del-1"})
    r2 = client.delete("/orders/1", headers={"X-Idempotency-Key": "del-1"})

    assert r1.json() == r2.json()
    assert r2.headers.get("X-Idempotency-Replayed") == "true"
    assert state["n"] == 1
