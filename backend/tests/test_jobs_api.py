"""C8 测试：失败作业只读 HTTP 端点（jobs_router）。

store 层的 list_failed / replay 已由 test_worker_jobs.py 覆盖；这里只测
api 层薄封装：路由注册正确、返回结构稳定（供前端/运维消费）。
"""

from __future__ import annotations

import sqlite3
from pathlib import Path


def _make_jobs_db(p: Path) -> None:
    conn = sqlite3.connect(p, isolation_level=None)
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS worker_jobs (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            idempotency_key TEXT    NOT NULL,
            job_type        TEXT    NOT NULL,
            payload         TEXT    NOT NULL DEFAULT '{}',
            status          TEXT    NOT NULL DEFAULT 'pending',
            priority        INTEGER NOT NULL DEFAULT 5,
            attempts        INTEGER NOT NULL DEFAULT 0,
            max_attempts    INTEGER NOT NULL DEFAULT 3,
            claimed_by      TEXT,
            claimed_at      TEXT,
            finished_at     TEXT,
            result          TEXT,
            error           TEXT,
            next_attempt_at TEXT,
            replay_count    INTEGER NOT NULL DEFAULT 0,
            last_replayed_at TEXT,
            last_replayed_by  TEXT,
            created_at      TEXT    NOT NULL,
            updated_at      TEXT    NOT NULL
        );
        CREATE UNIQUE INDEX IF NOT EXISTS uq_worker_jobs_idempotency
            ON worker_jobs(idempotency_key);
        """
    )
    conn.close()


def test_jobs_router_registers_failed_endpoint():
    from backend.src.apps.system.api.jobs_router import router

    paths = [getattr(r, "path", None) for r in router.routes]
    assert any(p and p.endswith("/failed") for p in paths), "GET /failed 必须注册"


def test_list_failed_endpoint_returns_stable_shape(tmp_path, monkeypatch):
    from backend.src.apps.system.api.jobs_router import list_failed_jobs
    from backend.src.shared.core.jobs import store

    p = tmp_path / "scheduler.db"
    _make_jobs_db(p)
    # 让 store 的默认库指向临时库（endpoint 走默认 db_path）
    monkeypatch.setattr(store, "JOBS_DB_PATH", p)

    # 空库 → total=0
    resp = list_failed_jobs(limit=10, offset=0)
    assert resp == {"total": 0, "items": []}

    # 造一条 failed 作业
    jid, _ = store.enqueue("t", max_attempts=1, idempotency_key="x1", db_path=p)
    claimed = store.claim_next("w", db_path=p)
    assert claimed is not None and claimed.id == jid
    store.fail(jid, "boom", db_path=p)

    resp = list_failed_jobs(limit=10, offset=0)
    assert resp["total"] == 1
    item = resp["items"][0]
    assert item["id"] == jid
    assert item["error"] == "boom"
    assert item["attempts"] == 1
    assert item["max_attempts"] == 1
    # 只读端点不应暴露重放写能力，但应透出 replay_count 供运维判断
    assert "replay_count" in item
