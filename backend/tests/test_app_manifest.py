"""I01+I02 测试：manifest 反向生成器 + 真扫描三方校验器。

核心性质：
- I01 是**忠实**反向生成（registry 顺序 = 装配顺序语义），必须确定性、可 --check。
- I02 是**只读**校验器：AST 扫描不 import 业务模块；registry 死条目判定要有运行时兜底，
  避免把聚合/re-export 的模块误报成 dead（easyxt / llm_settings.controllers 实测踩过）。
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import yaml

from backend.scripts.generate_app_manifest import (
    AppManifest,
    RootManifest,
    RouterEntry,
    collect_from_registry,
    manifests_to_texts,
    write_manifests,
)
from backend.scripts.verify_manifest import (
    scan_router_modules,
    verify,
)


def _fake_registry():
    return SimpleNamespace(
        _DDD_ROUTER_MODULES=[
            "backend.src.apps.alpha.api.controllers",
            "backend.src.apps.alpha.api.extra_router",
            "backend.src.apps.beta.api.controllers",
        ],
        _LEGACY_ROUTER_MODULES=[],
        _SKIP_MODULES={
            "backend.routers",
            "backend.src.apps",
            "backend.src.apps.alpha.api.helpers",
        },
        _ROUTER_OVERRIDES={
            ("backend.src.apps.alpha.api.extra_router", "router"): {
                "prefix": "/api/v1/extra",
                "domain": "Alpha",
            }
        },
    )


# ── I01：collect_from_registry ────────────────────────────────────────────────


class TestCollectFromRegistry:
    def test_groups_by_app_preserving_registry_order(self):
        apps, root = collect_from_registry(_fake_registry())
        assert [r.module for r in apps["alpha"].routers] == [
            "backend.src.apps.alpha.api.controllers",
            "backend.src.apps.alpha.api.extra_router",
        ], "registry 顺序必须原样保留（装配顺序语义）"
        assert apps["alpha"].kind == "ddd"

    def test_overrides_attached_to_module(self):
        apps, _ = collect_from_registry(_fake_registry())
        entry = apps["alpha"].routers[1]
        assert entry.overrides == [{"router": "router", "prefix": "/api/v1/extra", "domain": "Alpha"}]
        assert apps["alpha"].routers[0].overrides == []

    def test_app_level_skip_vs_global_skip(self):
        apps, root = collect_from_registry(_fake_registry())
        assert apps["alpha"].skip == ["backend.src.apps.alpha.api.helpers"]
        assert root.skip_global == ["backend.routers", "backend.src.apps"]

    def test_app_without_routers_is_worker(self):
        reg = _fake_registry()
        reg._SKIP_MODULES = set(reg._SKIP_MODULES) | {"backend.src.apps.gamma.api.legacy"}
        apps, _ = collect_from_registry(reg)
        assert apps["gamma"].kind == "worker"
        assert apps["gamma"].routers == []
        assert apps["gamma"].skip == ["backend.src.apps.gamma.api.legacy"]


class TestSerialize:
    def test_deterministic_and_roundtrip(self):
        apps, root = collect_from_registry(_fake_registry())
        apps["gamma"] = AppManifest(app="gamma", kind="worker", routers=[], skip=[])
        t1 = manifests_to_texts(apps, root)
        t2 = manifests_to_texts(apps, root)
        assert t1 == t2, "同输入必须同输出（--check 的前提）"
        data = yaml.safe_dump(apps["alpha"].to_yaml_dict(), allow_unicode=True, sort_keys=False)
        parsed = yaml.safe_load(data)
        assert parsed["app"] == "alpha"
        assert parsed["routers"][1]["overrides"][0]["prefix"] == "/api/v1/extra"

    def test_write_manifests(self, tmp_path):
        apps, root = collect_from_registry(_fake_registry())
        texts = manifests_to_texts(apps, root)
        written = write_manifests(tmp_path, texts)
        assert len(written) == len(texts)
        assert (tmp_path / "alpha/app.yaml").exists()
        assert (tmp_path / "_root.yaml").exists()


# ── I02：真扫描 ───────────────────────────────────────────────────────────────


def _make_api_tree(root: Path) -> None:
    """构造假 apps 树：
    alpha/api/router_mod.py      有 router = APIRouter(...)   → 应被扫出
    alpha/api/no_router.py       无 APIRouter                 → 不扫出
    alpha/api/nested/sub.py      子包里的 router              → 应被扫出
    alpha/api/__init__.py        包 init（当前扫描不含，仅保证不炸）
    alpha/core/not_api.py        api 层之外                   → 不考虑
    """
    api = root / "alpha/api"
    (api / "nested").mkdir(parents=True)
    (root / "alpha/core").mkdir(parents=True)
    (api / "router_mod.py").write_text("from fastapi import APIRouter\nrouter = APIRouter()\n", encoding="utf-8")
    (api / "no_router.py").write_text("X = 1\n", encoding="utf-8")
    (api / "__init__.py").write_text("", encoding="utf-8")
    (api / "nested/sub.py").write_text("from fastapi import APIRouter\nv2 = APIRouter(prefix='/x')\n", encoding="utf-8")
    (api / "nested/__init__.py").write_text("", encoding="utf-8")
    (root / "alpha/core/not_api.py").write_text(
        "from fastapi import APIRouter\nrouter = APIRouter()\n", encoding="utf-8"
    )
    (root / "alpha/__init__.py").write_text("", encoding="utf-8")


class TestScanRouterModules:
    def test_scan_finds_api_layer_routers_only(self, tmp_path):
        _make_api_tree(tmp_path)
        scanned, errors = scan_router_modules(tmp_path, skip=set())
        assert scanned == {
            "backend.src.apps.alpha.api.router_mod",
            "backend.src.apps.alpha.api.nested.sub",
        }
        assert errors == []

    def test_scan_respects_skip(self, tmp_path):
        _make_api_tree(tmp_path)
        scanned, _ = scan_router_modules(tmp_path, skip={"backend.src.apps.alpha.api.router_mod"})
        assert "backend.src.apps.alpha.api.router_mod" not in scanned
        assert "backend.src.apps.alpha.api.nested.sub" in scanned


# ── I02：verify 三方 diff ─────────────────────────────────────────────────────


class TestVerify:
    def test_full_consistency_zero_diff(self, tmp_path):
        _make_api_tree(tmp_path)
        reg = SimpleNamespace(
            _DDD_ROUTER_MODULES=[
                "backend.src.apps.alpha.api.router_mod",
                "backend.src.apps.alpha.api.nested.sub",
            ],
            _LEGACY_ROUTER_MODULES=[],
            _SKIP_MODULES=set(),
            _ROUTER_OVERRIDES={},
        )
        # manifest 与 registry 一致
        apps = {
            "alpha": AppManifest(
                app="alpha",
                kind="ddd",
                routers=[RouterEntry(module=m) for m in reg._DDD_ROUTER_MODULES],
                skip=[],
            )
        }
        write_manifests(tmp_path, manifests_to_texts(apps, RootManifest(skip_global=[])))
        report = verify(reg, apps_dir=tmp_path)
        assert report.ok, f"应零 diff：{report}"

    def test_dead_entry_detected_when_import_fails(self, tmp_path):
        _make_api_tree(tmp_path)
        reg = SimpleNamespace(
            _DDD_ROUTER_MODULES=["backend.src.apps.alpha.api.ghost"],  # 不存在
            _LEGACY_ROUTER_MODULES=[],
            _SKIP_MODULES=set(),
            _ROUTER_OVERRIDES={},
        )
        report = verify(reg, apps_dir=tmp_path)
        assert report.registry_dead == ["backend.src.apps.alpha.api.ghost"]

    def test_aggregated_entry_not_reported_dead(self, tmp_path):
        """聚合/re-export 模块：AST 扫不中但 import 后确有 APIRouter → 不算死条目。

        （easyxt 包 __init__ / llm_settings.controllers 的 re-export 实测踩过误报。）
        """
        _make_api_tree(tmp_path)
        beta = tmp_path / "beta/api"
        beta.mkdir(parents=True)
        (tmp_path / "beta/__init__.py").write_text("", encoding="utf-8")
        (beta / "__init__.py").write_text("", encoding="utf-8")
        (beta / "real.py").write_text("from fastapi import APIRouter\nreal = APIRouter()\n", encoding="utf-8")
        (beta / "agg.py").write_text(
            "from backend.src.apps.beta.api.real import real as real_router\n",
            encoding="utf-8",
        )

        import backend.src.apps as apps_pkg

        apps_pkg.__path__.append(str(tmp_path))  # 临时把 beta 挂进真包命名空间
        try:
            reg = SimpleNamespace(
                _DDD_ROUTER_MODULES=["backend.src.apps.beta.api.agg"],
                _LEGACY_ROUTER_MODULES=[],
                _SKIP_MODULES=set(),
                _ROUTER_OVERRIDES={},
            )
            report = verify(reg, apps_dir=tmp_path)
            assert "backend.src.apps.beta.api.agg" in report.registry_aggregated
            assert "backend.src.apps.beta.api.agg" not in report.registry_dead
        finally:
            apps_pkg.__path__.remove(str(tmp_path))
            for name in [k for k in sys.modules if k.startswith("backend.src.apps.beta")]:
                del sys.modules[name]

    def test_manifest_drift_detected(self, tmp_path):
        _make_api_tree(tmp_path)
        reg = SimpleNamespace(
            _DDD_ROUTER_MODULES=["backend.src.apps.alpha.api.router_mod"],
            _LEGACY_ROUTER_MODULES=[],
            _SKIP_MODULES=set(),
            _ROUTER_OVERRIDES={},
        )
        # manifest 写了别的模块 → 与 registry 不一致
        apps = {
            "alpha": AppManifest(
                app="alpha",
                kind="ddd",
                routers=[RouterEntry(module="backend.src.apps.alpha.api.no_router")],
                skip=[],
            )
        }
        write_manifests(tmp_path, manifests_to_texts(apps, RootManifest(skip_global=[])))
        report = verify(reg, apps_dir=tmp_path)
        assert report.manifest_vs_registry == [
            "backend.src.apps.alpha.api.no_router",
            "backend.src.apps.alpha.api.router_mod",
        ]
