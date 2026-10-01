"""J02+J02b+J03 测试：worker_jobs 持久化 job 层 + 后端开关 + 消费循环。

核心契约：
- 幂等（J02b P0）：UNIQUE(idempotency_key)，同键重复投递绝不产生第二行；
- 原子认领：任意拓扑下每个任务**恰好被执行一次**（J03 中间态安全性的根据）；
- 失败重试：attempts < max_attempts 放回 pending，用尽置 failed；
- 未注册 job_type：failed 不重试 + ERROR（绝不静默）；
- 开关语义与 MUST-01 裁定同构（大小写敏感、None≠""、非法响亮降级）。
"""

from __future__ import annotations

import logging
import sqlite3
import threading
from datetime import timedelta
from pathlib import Path

import pytest

from backend.src.shared.core.jobs import store
from backend.src.shared.core.jobs.backend import (
    DEFAULT_BACKEND,
    ENV_KEY,
    describe,
    parse_backend,
    reset_state_for_tests,
    resolve,
)
from backend.src.shared.core.jobs.consumer import (
    known_handlers,
    register_handler,
    run_handler_async,
    run_once,
)


@pytest.fixture(autouse=True)
def clean_backend_env(monkeypatch):
    monkeypatch.delenv(ENV_KEY, raising=False)
    reset_state_for_tests()
    yield
    reset_state_for_tests()


@pytest.fixture()
def jobs_db(tmp_path: Path) -> Path:
    """建一个已应用 0002 的临时 job 库（DDL 与 migration 逐字一致）。"""
    p = tmp_path / "scheduler.db"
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
            last_replayed_by TEXT,
            created_at      TEXT    NOT NULL,
            updated_at      TEXT    NOT NULL
        );
        CREATE UNIQUE INDEX IF NOT EXISTS uq_worker_jobs_idempotency
            ON worker_jobs(idempotency_key);
        CREATE INDEX IF NOT EXISTS idx_worker_jobs_status
            ON worker_jobs(status, priority, created_at);
        CREATE INDEX IF NOT EXISTS idx_worker_jobs_next_attempt
            ON worker_jobs(next_attempt_at, status, priority, created_at);
        """
    )
    conn.close()
    return p


def _rows(db: Path, sql: str, params: tuple = ()) -> list[tuple]:
    conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def _elapse_backoff(db: Path) -> None:
    """C5 测试辅助：把仍在退避的 pending 任务 next_attempt_at 拨回过去，模拟退避结束。

    退避机制下，fail() 会把可重试任务的下次认领时间推到未来；
    测试若要在单次用例内连续重试，需显式"快进时钟"才能再次认领。
    """
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "UPDATE worker_jobs SET next_attempt_at='2000-01-01T00:00:00+00:00' "
            "WHERE status='pending' AND next_attempt_at IS NOT NULL"
        )
        conn.commit()
    finally:
        conn.close()


class TestEnqueueIdempotency:
    def test_same_key_returns_same_job(self, jobs_db):
        j1, c1 = store.enqueue("t", {"a": 1}, idempotency_key="k1", db_path=jobs_db)
        j2, c2 = store.enqueue("t", {"a": 1}, idempotency_key="k1", db_path=jobs_db)
        assert c1 is True and c2 is False
        assert j1 == j2, "同键必须返回同一条既有任务"
        assert len(_rows(jobs_db, "SELECT id FROM worker_jobs")) == 1

    def test_default_key_is_content_hashed(self, jobs_db):
        j1, c1 = store.enqueue("crawl", {"src": "wasde"}, db_path=jobs_db)
        j2, c2 = store.enqueue("crawl", {"src": "wasde"}, db_path=jobs_db)
        assert c1 is True and c2 is False and j1 == j2, "同内容默认键必须自然去重"

    def test_different_payload_different_job(self, jobs_db):
        store.enqueue("crawl", {"src": "wasde"}, db_path=jobs_db)
        store.enqueue("crawl", {"src": "ams"}, db_path=jobs_db)
        assert len(_rows(jobs_db, "SELECT id FROM worker_jobs")) == 2

    def test_empty_job_type_rejected(self, jobs_db):
        with pytest.raises(ValueError):
            store.enqueue("  ", db_path=jobs_db)

    def test_enqueue_without_table_is_loud(self, tmp_path):
        p = tmp_path / "empty.db"
        p.touch()
        with pytest.raises(store.JobsError, match="0002"):
            store.enqueue("t", db_path=p)


class TestAtomicClaim:
    def test_claim_marks_and_orders(self, jobs_db):
        store.enqueue("t", {"n": "low"}, priority=9, db_path=jobs_db)
        store.enqueue("t", {"n": "high"}, priority=1, db_path=jobs_db)
        job = store.claim_next("w1", db_path=jobs_db)
        assert job is not None and job.payload == {"n": "high"}, "高优先级先认领"
        assert job.attempts == 1
        rows = _rows(jobs_db, "SELECT status, claimed_by FROM worker_jobs WHERE id=?", (job.id,))
        assert rows[0] == ("claimed", "w1")

    def test_claim_empty_returns_none(self, jobs_db):
        assert store.claim_next("w1", db_path=jobs_db) is None

    def test_two_workers_never_claim_same_job(self, jobs_db):
        """J03 中间态安全性的根据：并发认领零重复（多线程压测）。"""
        for i in range(20):
            store.enqueue("t", {"i": i}, idempotency_key=f"job-{i}", db_path=jobs_db)
        claimed: list[int] = []
        lock = threading.Lock()

        def worker():
            while True:
                job = store.claim_next("w", db_path=jobs_db)
                if job is None:
                    return
                with lock:
                    claimed.append(job.id)

        threads = [threading.Thread(target=worker) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert len(claimed) == 20
        assert len(set(claimed)) == 20, "同一任务被认领了两次 = 双执行事故"


class TestFinishFailRetry:
    def test_finish_sets_done_with_result(self, jobs_db):
        jid, _ = store.enqueue("t", db_path=jobs_db)
        store.claim_next("w", db_path=jobs_db)
        store.finish(jid, "ok", db_path=jobs_db)
        rows = _rows(jobs_db, "SELECT status, result FROM worker_jobs WHERE id=?", (jid,))
        assert rows[0] == ("done", "ok")

    def test_fail_retries_until_max_attempts(self, jobs_db):
        jid, _ = store.enqueue("t", max_attempts=2, db_path=jobs_db)
        store.claim_next("w", db_path=jobs_db)
        assert store.fail(jid, "boom1", db_path=jobs_db) is True  # attempts=1 < 2 → 放回 pending（带退避）
        _elapse_backoff(jobs_db)  # 退避结束，允许再次认领
        store.claim_next("w", db_path=jobs_db)
        assert store.fail(jid, "boom2", db_path=jobs_db) is False  # attempts=2 → failed
        rows = _rows(jobs_db, "SELECT status, error FROM worker_jobs WHERE id=?", (jid,))
        assert rows[0][0] == "failed" and "boom2" in rows[0][1]


class TestRecoverStale:
    def test_stale_claimed_back_to_pending(self, jobs_db):
        jid, _ = store.enqueue("t", max_attempts=3, db_path=jobs_db)
        store.claim_next("w", db_path=jobs_db)
        # 把 claimed_at 拨回 1 小时前
        conn = sqlite3.connect(jobs_db)
        conn.execute("UPDATE worker_jobs SET claimed_at=datetime('now','-1 hour') WHERE id=?", (jid,))
        conn.commit()
        conn.close()
        assert store.recover_stale(older_than=timedelta(minutes=10), db_path=jobs_db) == 1
        rows = _rows(jobs_db, "SELECT status, attempts FROM worker_jobs WHERE id=?", (jid,))
        assert rows[0][0] == "pending" and rows[0][1] == 1

    def test_recent_claimed_untouched(self, jobs_db):
        store.enqueue("t", db_path=jobs_db)
        store.claim_next("w", db_path=jobs_db)
        assert store.recover_stale(older_than=timedelta(minutes=10), db_path=jobs_db) == 0


class TestConsumerLoop:
    def test_run_once_executes_and_finishes(self, jobs_db):
        seen = {}

        def handler(payload):
            seen.update(payload)
            return f"did {payload['n']}"

        register_handler("unit_test", handler)
        store.enqueue("unit_test", {"n": 42}, idempotency_key="u1", db_path=jobs_db)
        assert run_once("w", db_path=jobs_db) is True
        assert seen == {"n": 42}
        rows = _rows(jobs_db, "SELECT status, result FROM worker_jobs")
        assert rows[0][0] == "done" and rows[0][1] == "did 42"

    def test_run_once_empty_queue_returns_false(self, jobs_db):
        assert run_once("w", db_path=jobs_db) is False

    def test_run_once_retry_then_failed(self, jobs_db):
        calls = {"n": 0}

        def flaky(payload):
            calls["n"] += 1
            raise RuntimeError("flaky")

        register_handler("flaky", flaky)
        store.enqueue("flaky", max_attempts=2, idempotency_key="f1", db_path=jobs_db)
        assert run_once("w", db_path=jobs_db) is True  # 第 1 次失败 → 放回 pending（带退避）
        _elapse_backoff(jobs_db)  # 退避结束，允许再次认领
        assert run_once("w", db_path=jobs_db) is True  # 第 2 次失败 → failed
        assert run_once("w", db_path=jobs_db) is False  # 队列空
        assert calls["n"] == 2, "max_attempts=2 意味着最多执行 2 次"
        rows = _rows(jobs_db, "SELECT status FROM worker_jobs")
        assert rows[0][0] == "failed"

    def test_unregistered_job_type_fails_without_retry(self, jobs_db, caplog):
        store.enqueue("ghost", {}, idempotency_key="g1", db_path=jobs_db)
        with caplog.at_level(logging.ERROR, logger="backend.src.shared.core.jobs.consumer"):
            assert run_once("w", db_path=jobs_db) is True
        rows = _rows(jobs_db, "SELECT status, error FROM worker_jobs")
        assert rows[0][0] == "failed" and "ghost" in rows[0][1]
        assert any("ghost" in r.getMessage() for r in caplog.records)

    def test_parity_ping_in_process_vs_claim_path(self, jobs_db):
        """对拍：memory 通道（run_handler_async）与 db 通道（claim+run_once）同构。"""
        import asyncio

        from backend.src.shared.core.jobs.handlers_builtin import register_builtin_handlers

        register_builtin_handlers()
        # 两条通道执行同一 job_type + payload
        r1 = asyncio.run(run_handler_async("ping", {"k": 1}))
        store.enqueue("ping", {"k": 1}, idempotency_key="parity1", db_path=jobs_db)
        run_once("w", db_path=jobs_db)
        r2 = _rows(jobs_db, "SELECT result FROM worker_jobs")[0][0]
        assert r1.startswith("pong {'k': 1} @"), r1
        assert r2.startswith("pong {'k': 1} @"), r2
        # 时间戳不同但结构一致 —— 对拍的结构性保证来自同一 handler 注册表

    def test_ping_registered_via_builtin(self):
        from backend.src.shared.core.jobs.handlers_builtin import register_builtin_handlers

        register_builtin_handlers()
        assert "ping" in known_handlers()


class TestBackendSwitch:
    def test_parse_semantics(self):
        assert parse_backend(None) == (DEFAULT_BACKEND, True)
        assert parse_backend("db") == ("db", True)
        assert parse_backend("memory") == ("memory", True)
        for bad in ["", "  ", "DB", "Memory", "1", "bogus"]:
            assert parse_backend(bad) == (DEFAULT_BACKEND, False), bad

    def test_resolve_frozen_and_invalid_loud(self, monkeypatch, caplog):
        monkeypatch.setenv(ENV_KEY, "db")
        assert resolve() == "db"
        monkeypatch.setenv(ENV_KEY, "bogus")
        assert resolve() == "db", "冻结后运行中改 env 不影响"
        reset_state_for_tests()
        monkeypatch.setenv(ENV_KEY, "bogus")
        with caplog.at_level(logging.ERROR, logger="backend.src.shared.core.jobs.backend"):
            assert resolve() == DEFAULT_BACKEND
        assert any(r.levelno >= logging.ERROR for r in caplog.records)
        assert describe()["valid"] is False

    def test_default_stats_shape(self, jobs_db):
        store.enqueue("t", idempotency_key="s1", db_path=jobs_db)
        assert store.stats(db_path=jobs_db) == {"pending": 1}


class TestBackoffRetry:
    def test_fail_writes_future_backoff(self, jobs_db):
        jid, _ = store.enqueue("t", max_attempts=3, db_path=jobs_db)
        store.claim_next("w", db_path=jobs_db)
        assert store.fail(jid, "boom", db_path=jobs_db) is True
        at = _rows(jobs_db, "SELECT next_attempt_at FROM worker_jobs WHERE id=?", (jid,))[0][0]
        assert at is not None, "可重试必须写入 next_attempt_at"
        from datetime import datetime, timezone

        assert at > datetime.now(timezone.utc).isoformat(timespec="seconds"), "退避点应在未来"

    def test_no_retry_has_null_backoff(self, jobs_db):
        jid, _ = store.enqueue("t", max_attempts=1, db_path=jobs_db)
        store.claim_next("w", db_path=jobs_db)
        assert store.fail(jid, "boom", db_path=jobs_db) is False  # attempts=1 >= max 1 → 不重试
        at = _rows(jobs_db, "SELECT next_attempt_at FROM worker_jobs WHERE id=?", (jid,))[0][0]
        assert at is None

    def test_claim_respects_backoff(self, jobs_db):
        jid, _ = store.enqueue("t", max_attempts=3, db_path=jobs_db)
        store.claim_next("w", db_path=jobs_db)
        store.fail(jid, "boom", db_path=jobs_db)  # 写入未来 next_attempt_at
        assert store.claim_next("w2", db_path=jobs_db) is None, "退避期间不应被认领"
        conn = sqlite3.connect(jobs_db)
        conn.execute("UPDATE worker_jobs SET next_attempt_at='2000-01-01T00:00:00+00:00' WHERE id=?", (jid,))
        conn.commit()
        conn.close()
        assert store.claim_next("w3", db_path=jobs_db) is not None, "退避点过后应可认领"

    def test_backpressure(self, jobs_db, monkeypatch):
        monkeypatch.setenv("JOB_QUEUE_MAX", "2")
        store.enqueue("t", idempotency_key="a", db_path=jobs_db)
        store.enqueue("t", idempotency_key="b", db_path=jobs_db)
        with pytest.raises(store.JobQueueFull):
            store.enqueue("t", idempotency_key="c", db_path=jobs_db)


class TestStaleTiers:
    def test_tiered_cutoff_recovers_earlier(self, jobs_db, monkeypatch):
        monkeypatch.setenv("JOB_STALE_TIERS", "slow:1")  # 该类 1 分钟即判 stale
        jid, _ = store.enqueue("slow", max_attempts=3, db_path=jobs_db)
        store.claim_next("w", db_path=jobs_db)
        conn = sqlite3.connect(jobs_db)
        conn.execute("UPDATE worker_jobs SET claimed_at=datetime('now','-2 minutes') WHERE id=?", (jid,))
        conn.commit()
        conn.close()
        assert store.recover_stale(db_path=jobs_db) == 1
        rows = _rows(jobs_db, "SELECT status, attempts FROM worker_jobs WHERE id=?", (jid,))
        assert rows[0][0] == "pending" and rows[0][1] == 1


class TestJobReplay:
    """C8：失败作业只读查看 + 人工重放。"""

    def test_list_failed_empty_when_none(self, jobs_db):
        assert store.list_failed(db_path=jobs_db) == []

    def test_replay_single_failed_resets_and_re_enqueues(self, jobs_db):
        jid, _ = store.enqueue("t", max_attempts=1, idempotency_key="r1", db_path=jobs_db)
        store.claim_next("w", db_path=jobs_db)
        assert store.fail(jid, "boom", db_path=jobs_db) is False  # → failed
        failed = store.list_failed(db_path=jobs_db)
        assert len(failed) == 1 and failed[0].id == jid

        assert store.replay_job(jid, operator="zhang.san", db_path=jobs_db) is True
        # 重放后变为 pending，可被重新认领
        job = store.claim_next("w2", db_path=jobs_db)
        assert job is not None and job.id == jid and job.attempts == 1
        # 审计留痕
        row = _rows(
            jobs_db,
            "SELECT replay_count, last_replayed_by, error, attempts FROM worker_jobs WHERE id=?",
            (jid,),
        )[0]
        assert row[0] == 1 and row[1] == "zhang.san" and row[2] is None and row[3] == 1

    def test_replay_ignores_non_failed(self, jobs_db):
        jid, _ = store.enqueue("t", idempotency_key="r2", db_path=jobs_db)  # 仍在 pending
        assert store.replay_job(jid, db_path=jobs_db) is False
        # pending 作业不受影响
        assert store.stats(db_path=jobs_db) == {"pending": 1}

    def test_replay_failed_bulk(self, jobs_db):
        for i in range(3):
            jid, _ = store.enqueue("t", max_attempts=1, idempotency_key=f"b{i}", db_path=jobs_db)
            store.claim_next("w", db_path=jobs_db)
            store.fail(jid, "boom", db_path=jobs_db)
        assert len(store.list_failed(db_path=jobs_db)) == 3
        n = store.replay_failed(operator="nightly", limit=2, db_path=jobs_db)
        assert n == 2
        # 2 条回到 pending，1 条仍是 failed
        assert store.stats(db_path=jobs_db) == {"pending": 2, "failed": 1}
