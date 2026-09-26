"""I04 测试：router_registry 从 import-scan 切到 manifest 驱动装配。

不变量（与 verify_manifest 的 diff=0 互为表里）：
- manifest 驱动注册的 router 集合 == 旧 import-scan 注册的 router 集合（切了等于没切）。
- manifest 缺失/解析失败时，回退 import-scan 并打印明确 WARNING（中断安全）。

覆盖两条路径：
  (1) manifest 驱动装配（主路径）
  (2) manifest 缺失 → 回退 import-scan（安全降级）
"""

from __future__ import annotations

import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.src.bootstrap import router_registry as rr

LOGGER_NAME = "backend.src.bootstrap.router_registry"


def _route_set(app: FastAPI) -> set[tuple[str, str]]:
    return {tuple(r) for r in rr.get_registered_routes(app)}


def _norm_override(d: dict) -> dict:
    return {k: v for k, v in d.items() if v}


# ── (1) manifest 驱动装配 ──────────────────────────────────────────────────


def test_manifest_modules_equal_registry_modules():
    """manifest routers[].module 集合应 == _DDD + _LEGACY 集合（I03 diff=0 的复验）。"""
    manifest_modules, _ = rr.load_manifest_assembly()
    registry_modules = list(rr._LEGACY_ROUTER_MODULES) + list(rr._DDD_ROUTER_MODULES)
    assert set(manifest_modules) == set(registry_modules)


def test_manifest_override_map_matches_router_overrides():
    """manifest overrides[] 推导出的覆盖表应 == 硬编码 _ROUTER_OVERRIDES（归一化后）。"""
    manifest_modules, manifest_overrides = rr.load_manifest_assembly()
    norm_mo = {k: _norm_override(v) for k, v in manifest_overrides.items()}
    norm_ro = {k: _norm_override(v) for k, v in rr._ROUTER_OVERRIDES.items()}
    assert norm_mo == norm_ro


def test_register_via_manifest_matches_import_scan():
    """决定性不变量：manifest 路径注册的 (path, methods) 集合 == import-scan 路径。"""
    app_scan = FastAPI()
    rr._register_via_import_scan(app_scan)
    routes_scan = _route_set(app_scan)

    app_manifest = FastAPI()
    rr._register_via_manifest(app_manifest)
    routes_manifest = _route_set(app_manifest)

    assert routes_scan == routes_manifest
    # 路由数非空（确认确实注册了，而非两边都空）
    assert len(routes_scan) > 0


def test_register_routers_uses_manifest_by_default():
    """register_routers 默认走 manifest 主路径，且路由集合与 import-scan 对等。"""
    app = FastAPI()
    rr.register_routers(app)
    assert rr.get_assembly_stats()["source"] == "manifest"
    assert _route_set(app) == _route_set(_build_scan_app())
    # /health 必须可达（system/api/health 在 manifest 中）
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def _build_scan_app() -> FastAPI:
    app = FastAPI()
    rr._register_via_import_scan(app)
    return app


# ── (2) manifest 缺失 → 回退 import-scan ───────────────────────────────────


def test_register_routers_falls_back_on_missing_manifest(monkeypatch, caplog):
    """manifest 不可用时回退 import-scan，打印明确 WARNING，且不崩、路由不空。"""
    monkeypatch.setattr(
        rr, "load_manifest_assembly", lambda: (_ for _ in ()).throw(rr.ManifestUnavailable("simulated"))
    )

    app = FastAPI()
    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        rr.register_routers(app)

    # 回退路径生效
    assert rr.get_assembly_stats()["source"] == "import-scan(fallback)"
    # 路由集合与正常 import-scan 一致（不因回退而丢失）
    assert _route_set(app) == _route_set(_build_scan_app())
    # 明确 WARNING（不静默、不崩）
    warns = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any("manifest 不可用" in w for w in warns)


def test_register_via_manifest_propagates_manifest_unavailable(monkeypatch):
    """manifest 目录无 app.yaml 时，load_manifest_assembly 抛 ManifestUnavailable（供上层回退）。"""
    import tempfile
    from pathlib import Path

    # 一个不含 apps/ 子目录的临时目录 → loader 找不到任何 app.yaml
    empty_root = Path(tempfile.mkdtemp())
    monkeypatch.setattr(rr, "BACKEND_SRC_DIR", empty_root, raising=False)
    try:
        with pytest.raises(rr.ManifestUnavailable):
            rr.load_manifest_assembly()
    finally:
        monkeypatch.setattr(
            rr,
            "BACKEND_SRC_DIR",
            __import__("backend.src.shared.core.paths", fromlist=["BACKEND_SRC_DIR"]).BACKEND_SRC_DIR,
            raising=False,
        )
