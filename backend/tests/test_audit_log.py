"""审计日志单元测试 — backend/core/audit.py"""

from __future__ import annotations

import importlib
import json
import logging

import pytest

# 注意：必须模块级导入 —— 文件启用了 PEP 563（字符串化注解），FastAPI 解析路由
# 参数注解时只查模块全局命名空间；函数内局部导入会导致 Request 被当成 query 参数
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from backend.src.shared.core import audit as audit_mod
from backend.src.shared.core.config import settings


@pytest.fixture
def audit_module(tmp_path, monkeypatch):
    """在临时目录初始化审计模块（每个用例独占 FileHandler）。"""
    # audit.py 读 settings.AUDIT_LOG_DIR 单例（非 os.getenv），setenv 无效，须直接 patch 字段
    monkeypatch.setattr(settings, "AUDIT_LOG_DIR", str(tmp_path))

    importlib.reload(audit_mod)

    # ⚠️ 这里**必须显式装 FileHandler**，不能指望 audit._get_audit_logger() 惰性建通道。
    #
    # 原因（2026-11-11 实证）：pytest ≥8.4 的 logging 插件会把 LogCaptureHandler
    # 挂到**所有已存在的 logger** 上（不再只是 root）。于是 audit._get_audit_logger()
    # 里的 `if not logger.handlers:` 永远不成立 → 永远不装 FileHandler → 事件只进
    # pytest 的内存捕获，**tmp_path/audit.log 永远不生成**。
    # 症状是典型的顺序敏感假红：本文件单跑 4/4 绿；与 test_write_audit_middleware.py
    # 同跑时 3/4 条 FileNotFoundError（全量套件里必然触发）。
    #
    # 范式与 backend/tests/test_write_audit_middleware.py 完全一致（仓库内既有正解）：
    # 清 handler → 显式装指向本用例 tmp_path 的 FileHandler → level=INFO、
    # propagate=False（审计是独立通道，不混流进应用日志）→ teardown 摘干净。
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

    # 清理 handler，避免污染其他测试
    for h in list(lg.handlers):
        lg.removeHandler(h)
        h.close()
    lg.propagate = True
    importlib.reload(audit_mod)


def test_audit_event_jsonl(audit_module, tmp_path):
    audit_module.audit_event(
        "crawler.fetch_all.start",
        user="admin",
        resource="sources=all",
        result="started",
        ip="10.0.0.8",
        detail={"job_id": "j1"},
        request_id="req-42",
    )
    lines = (tmp_path / "audit.log").read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    event = json.loads(lines[0])
    assert event["action"] == "crawler.fetch_all.start"
    assert event["user"] == "admin"
    assert event["resource"] == "sources=all"
    assert event["result"] == "started"
    assert event["ip"] == "10.0.0.8"
    assert event["request_id"] == "req-42"
    assert event["detail"] == {"job_id": "j1"}
    assert "ts" in event


def test_audit_defaults_anonymous(audit_module, tmp_path):
    audit_module.audit_event("paper.order.submit")
    event = json.loads((tmp_path / "audit.log").read_text(encoding="utf-8").strip())
    assert event["user"] == "anonymous"
    assert event["result"] == "ok"


def test_audit_never_raises(audit_module, monkeypatch):
    # 写入目标不可用时不得抛异常（降级 stderr / 静默失败均不应影响主流程）
    monkeypatch.setattr(audit_module, "_get_audit_logger", lambda: (_ for _ in ()).throw(RuntimeError("boom")))
    audit_module.audit_event("x.y")  # 不应抛出


def test_audit_from_request_extracts_ip(audit_module, tmp_path):
    app = FastAPI()

    @app.post("/t")
    async def t(request: Request):
        audit_module.audit_from_request(request, action="t.act", resource="r1", result="ok")
        return {"ok": True}

    client = TestClient(app)
    resp = client.post("/t", headers={"X-Forwarded-For": "203.0.113.9, 10.0.0.1", "X-Request-ID": "rid-1"})
    assert resp.status_code == 200, f"unexpected: {resp.status_code} {resp.text[:300]}"

    event = json.loads((tmp_path / "audit.log").read_text(encoding="utf-8").strip())
    assert event["action"] == "t.act"
    assert event["ip"] == "203.0.113.9"  # 取 XFF 第一跳
    assert event["request_id"] == "rid-1"
