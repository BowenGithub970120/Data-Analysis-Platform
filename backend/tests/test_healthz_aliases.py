"""健康探针别名测试 — /healthz 与 /readyz（系统设计 §5.2.1）"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def health_client():
    from backend.src.apps.system.api.health import router

    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_healthz_alias(health_client):
    r = health_client.get("/healthz")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["service"] == "art-quant-api"


def test_readyz_alias(health_client):
    r = health_client.get("/readyz")
    # DB 可达 → 200 ready；不可达 → 503 not_ready；两者都算探针行为正确
    assert r.status_code in (200, 503)
    body = r.json()
    if r.status_code == 200:
        assert body["status"] == "ready"
    else:
        assert body["status"] == "not_ready"


def test_original_endpoints_unchanged(health_client):
    assert health_client.get("/health").status_code == 200
