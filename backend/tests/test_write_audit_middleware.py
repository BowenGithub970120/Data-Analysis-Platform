"""写方法审计兜底中间件 + 动态标识符白名单收口测试"""

from __future__ import annotations

import json
import logging

import pytest

# 模块级导入：FastAPI 解析路由参数注解需查模块全局命名空间（PEP 563 兼容）
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from backend.src.shared.core import audit as audit_mod
from backend.src.shared.core.config import settings


@pytest.fixture
def audit_module(tmp_path, monkeypatch):
    """在临时目录初始化审计模块（每个用例独占 FileHandler）。"""
    # settings 是进程级单例：全量套件里其他用例可能改过这两个字段，
    # 显式强制开启并绑定本用例目录，避免跨测试污染。
    monkeypatch.setattr(settings, "AUDIT_WRITE_MIDDLEWARE", True)
    monkeypatch.setattr(settings, "AUDIT_LOG_DIR", str(tmp_path))
    # audit._get_audit_logger() 是懒加载 + 全局 "audit" logger 单例：仅清 handler
    # 不够 —— 其他用例可能已把 propagate 改回 True 或把 handler 绑到旧目录。
    # 这里直接装一个指向本用例 tmp_path 的 FileHandler，彻底隔离。
    lg = logging.getLogger("audit")
    for h in list(lg.handlers):
        lg.removeHandler(h)
        h.close()
    handler = logging.FileHandler(tmp_path / "audit.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(message)s"))
    lg.addHandler(handler)
    lg.setLevel(logging.INFO)
    lg.propagate = False
    yield audit_mod
    for h in list(lg.handlers):
        lg.removeHandler(h)
        h.close()
    lg.propagate = True


def _build_app() -> FastAPI:
    from backend.src.shared.core.middleware.audit_write import AuditWriteMiddleware

    app = FastAPI()
    app.add_middleware(AuditWriteMiddleware)

    @app.post("/echo")
    async def echo():
        return {"ok": True}

    @app.post("/denied")
    async def denied():
        raise HTTPException(status_code=403, detail="no")

    @app.put("/boom")
    async def boom():
        raise HTTPException(status_code=500, detail="boom")

    @app.get("/read")
    async def read():
        return {"ok": True}

    return app


def _events(tmp_path):
    log = tmp_path / "audit.log"
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").strip().splitlines() if line]


def test_write_methods_audited_read_skipped(audit_module, tmp_path):
    client = TestClient(_build_app())
    assert client.post("/echo").status_code == 200
    assert client.get("/read").status_code == 200

    events = _events(tmp_path)
    assert len(events) == 1
    ev = events[0]
    assert ev["action"] == "http.write"
    assert ev["resource"] == "/echo"
    assert ev["result"] == "ok"


def test_write_result_mapping(audit_module, tmp_path):
    client = TestClient(_build_app(), raise_server_exceptions=False)
    assert client.post("/denied").status_code == 403
    assert client.put("/boom").status_code == 500

    results = {ev["resource"]: ev["result"] for ev in _events(tmp_path)}
    assert results["/denied"] == "denied"
    assert results["/boom"] == "failed"


def test_audit_write_middleware_can_be_disabled(audit_module, tmp_path, monkeypatch):
    # 中间件读 settings.AUDIT_WRITE_MIDDLEWARE 单例（非 os.getenv），须直接 patch 字段
    monkeypatch.setattr(settings, "AUDIT_WRITE_MIDDLEWARE", False)
    client = TestClient(_build_app())
    assert client.post("/echo").status_code == 200
    assert _events(tmp_path) == []


# ── 动态表名/列名白名单收口 ──────────────────────────────────────────────


def test_create_tab_whitelist_and_key_validation():
    from fastapi import HTTPException

    from backend.src.apps.market_data.infrastructure.system import base_data_service as svc

    # 非白名单表 → 拒绝（防配置投毒绕过 safe_table_name）
    with pytest.raises(HTTPException) as exc:
        svc.create_tab("evil-tab", " Evil", "sqlite_master")
    assert exc.value.status_code == 400

    # 非法 key 字符 → 拒绝
    with pytest.raises(HTTPException) as exc:
        svc.create_tab("a b", "X", "products")
    assert exc.value.status_code == 400

    # 非法排序字段 → 拒绝
    with pytest.raises(HTTPException) as exc:
        svc.create_tab("tmp-ok", "X", "products", order_by="1; DROP TABLE products")
    assert exc.value.status_code == 400

    # 合法注册 → 成功（测试后清理）
    try:
        cfg = svc.create_tab("test-tab-guard", "测试", "products", order_by="product_name")
        assert cfg["table"] == "products"
        assert "test-tab-guard" in svc.GENERIC_TABLE_CONFIG
    finally:
        svc.GENERIC_TABLE_CONFIG.pop("test-tab-guard", None)

    # 重复注册 → 409
    svc.GENERIC_TABLE_CONFIG["dup-guard"] = {"table": "products", "order_by": None}
    try:
        with pytest.raises(HTTPException) as exc:
            svc.create_tab("dup-guard", "X", "products")
        assert exc.value.status_code == 409
    finally:
        svc.GENERIC_TABLE_CONFIG.pop("dup-guard", None)


def test_beef_update_article_column_whitelist():
    from backend.src.apps.market_data.infrastructure.beef_service import BeefService

    service = BeefService.__new__(BeefService)  # 校验发生在任何 DB 访问之前
    with pytest.raises(ValueError, match="非法的文章更新列"):
        service.update_article(1, {"title": "ok", "is_admin = 1": "evil"})
    # 合法列不会在白名单层报错（无 DB 连接，仅在执行层失败）
    with pytest.raises(Exception) as exc:  # noqa: B017 — 具体异常类型取决于 sqlite 环境
        service.update_article(1, {"title": "x"})
    assert "非法的文章更新列" not in str(exc.value)


def test_hardcoded_query_helpers_guard_evil_tables():
    from backend.src.apps.crawler.cattle_global.api import agridata_extra, canada_router

    with pytest.raises(ValueError):
        canada_router._query("articles; DROP TABLE x", "id", [])
    with pytest.raises(ValueError):
        agridata_extra._query_agridata_table("t; DROP TABLE x")
