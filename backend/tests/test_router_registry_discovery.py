"""router_registry 回归测试：守护 DDD 模块显式注册列表的残留引用问题。

事故背景（2026-08-29）：article 应用被删除后，``_DDD_ROUTER_MODULES`` 仍残留
``backend.src.apps.article.api.controllers``，导致每次启动刷一条
"Failed to import ... No module named 'backend.src.apps.article'" ERROR。

修复后增加以下守护：
- 显式声明的模块缺失时，装配不抛异常、不产生 ERROR 日志、
  产生 WARNING 日志且该模块被跳过（不注册任何路由）。
- 异常分类：ModuleNotFoundError 降级为 WARNING；其余 import 异常保持 ERROR。
- 静态守卫：_DDD_ROUTER_MODULES 中每个模块都必须可导入
  （防止下次删除应用时漏清理 registry 再次复发）。

I04（2026-09-26）：register_routers 改为 manifest 优先、import-scan 兜底。
本文件的"残留模块"守护现在归属 import-scan 兜底路径（_register_via_import_scan），
故相关用例直接对该路径断言（manifest 路径在 test_i04_manifest_assembly.py 覆盖）。
"""

import importlib
import logging

import pytest
from fastapi import FastAPI

from backend.src.bootstrap import router_registry

LOGGER_NAME = "backend.src.bootstrap.router_registry"
STALE_MODULE = "backend.src.apps.article.api.controllers"


@pytest.fixture()
def registry_with_only_stale_module(monkeypatch):
    """把注册列表隔离为只剩一个"已删除模块"的引用，避免 legacy/easyxt 副作用拖慢测试。"""
    monkeypatch.setattr(router_registry, "_DDD_ROUTER_MODULES", [STALE_MODULE])
    monkeypatch.setattr(router_registry, "_LEGACY_ROUTER_MODULES", [])
    return router_registry


def test_register_routers_survives_stale_ddd_module(registry_with_only_stale_module, caplog):
    """残留模块引用不应使 import-scan 兜底路径崩溃或刷 ERROR；应降级 WARNING 并跳过。

    I04 后 register_routers 默认走 manifest（不读被 monkeypatch 的硬编码表），
    故此处直接断言 import-scan 兜底路径 _register_via_import_scan 的行为。
    """
    app = FastAPI()
    baseline_routes = len(app.routes)

    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        router_registry._register_via_import_scan(app)

    # 不抛异常：路由数保持 FastAPI 默认（残留模块被跳过，未注册任何路由）
    assert len(app.routes) == baseline_routes

    records = caplog.records
    # 没有任何 ERROR 级日志
    assert not [r for r in records if r.levelno >= logging.ERROR]
    # 有且仅有对残留模块的 WARNING 提示
    warnings = [r for r in records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "Module not found" in warnings[0].getMessage()
    assert STALE_MODULE in warnings[0].getMessage()


@pytest.mark.parametrize(
    ("exc", "expected_levelno"),
    [
        (ModuleNotFoundError("No module named 'backend.src.apps.ghost'"), logging.WARNING),
        (RuntimeError("boom"), logging.ERROR),
    ],
)
def test_discover_routers_in_module_error_classification(monkeypatch, caplog, exc, expected_levelno):
    """import 异常分类：ModuleNotFoundError → WARNING；其余异常 → ERROR。"""

    def fake_import_module(name: str):
        raise exc

    monkeypatch.setattr(importlib, "import_module", fake_import_module)

    with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
        result = router_registry._discover_routers_in_module("backend.src.apps.ghost.api.controllers")

    assert result == []
    assert caplog.records and caplog.records[0].levelno == expected_levelno


@pytest.mark.parametrize("module_name", router_registry._DDD_ROUTER_MODULES)
def test_ddd_router_modules_are_importable(module_name):
    """静态守卫：所有显式声明的 DDD 模块必须可导入（防删包漏 registry 复发）。"""
    importlib.import_module(module_name)
