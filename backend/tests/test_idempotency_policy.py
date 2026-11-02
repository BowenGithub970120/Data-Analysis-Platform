"""C10：写接口幂等键必带策略测试。

覆盖：
- 策略判定函数 is_idempotency_required（前缀 / 方法 / 查询串）
- 强制开关关闭时缺键透传（保持现状，不打断前端）
- 强制开关开启时，必带路径缺键 → 400 + IDEMPOTENCY_KEY_REQUIRED
- 非必带路径 / GET 缺键 → 透传
- 带键请求去重逻辑不受影响
"""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.src.shared.core.config import settings
from backend.src.shared.core.errors.codes import ErrorCode
from backend.src.shared.core.middleware.idempotency import IdempotencyMiddleware
from backend.src.shared.core.middleware.idempotency_policy import (
    is_enforcement_enabled,
    is_idempotency_required,
)


def _make_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(IdempotencyMiddleware)

    @app.post("/api/orders")
    async def create_order():
        return {"ok": True, "id": 1}

    @app.post("/api/other")
    async def other():
        return {"ok": True}

    @app.get("/api/orders")
    async def list_orders():
        return {"ok": True}

    return app


def test_policy_prefix_and_method():
    assert is_idempotency_required("POST", "/api/orders")
    assert is_idempotency_required("POST", "/api/orders/123/cancel")
    # 真库策略路由（2026-11-02 起；旧 "/api/strategies" 内存假实现面已下线）
    assert is_idempotency_required("POST", "/api/strategy")
    assert is_idempotency_required("PUT", "/api/strategy/1")
    # 前缀匹配不得误伤同前缀的兄弟路由面
    assert not is_idempotency_required("POST", "/api/strategy-version/list")
    assert not is_idempotency_required("GET", "/api/orders")  # GET 永不要求
    assert not is_idempotency_required("POST", "/api/other")  # 不在清单
    assert is_idempotency_required("POST", "/api/orders?x=1")  # 查询串忽略仍命中


def test_enforcement_flag(monkeypatch):
    # settings \u5355\u4f8b\u5bfc\u5165\u671f\u56fa\u5316\uff08pydantic\uff09\uff0csetenv \u4e0d\u751f\u6548\u2014\u2014patch \u5c5e\u6027\uff08\u9879\u76ee\u5df2\u77e5\u9677\u9631\uff09
    monkeypatch.setattr(settings, "IDEMPOTENCY_ENFORCE", False)
    assert is_enforcement_enabled() is False
    monkeypatch.setattr(settings, "IDEMPOTENCY_ENFORCE", True)
    assert is_enforcement_enabled() is True


def test_required_path_missing_key_returns_400_when_enforced(monkeypatch):
    monkeypatch.setattr(settings, "IDEMPOTENCY_ENFORCE", True)
    client = TestClient(_make_app())
    resp = client.post("/api/orders", json={})
    assert resp.status_code == 400
    body = resp.json()
    assert body["code"] == ErrorCode.IDEMPOTENCY_KEY_REQUIRED.value == "4009"
    assert "request_id" in body and body["request_id"]


def test_required_path_missing_key_passthrough_when_not_enforced(monkeypatch):
    monkeypatch.delenv("IDEMPOTENCY_ENFORCE", raising=False)
    client = TestClient(_make_app())
    resp = client.post("/api/orders", json={})
    assert resp.status_code == 200
    assert resp.json() == {"ok": True, "id": 1}


def test_non_required_path_missing_key_passthrough(monkeypatch):
    monkeypatch.setenv("IDEMPOTENCY_ENFORCE", "1")
    client = TestClient(_make_app())
    resp = client.post("/api/other", json={})
    assert resp.status_code == 200


def test_get_never_required(monkeypatch):
    monkeypatch.setenv("IDEMPOTENCY_ENFORCE", "1")
    client = TestClient(_make_app())
    resp = client.get("/api/orders")
    assert resp.status_code == 200


def test_key_present_still_dedupes(monkeypatch):
    monkeypatch.setenv("IDEMPOTENCY_ENFORCE", "1")
    client = TestClient(_make_app())
    r1 = client.post("/api/orders", json={"k": 1}, headers={"X-Idempotency-Key": "abc"})
    r2 = client.post("/api/orders", json={"k": 2}, headers={"X-Idempotency-Key": "abc"})
    assert r1.status_code == 200
    # 同键重放：返回首次响应 + 重放标记
    assert r2.status_code == 200
    assert r2.headers.get("X-Idempotency-Replayed") == "true"
    assert r2.json() == r1.json()
