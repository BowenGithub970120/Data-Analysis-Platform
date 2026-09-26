"""H01：SqliteUoW 最小单元OfWork 测试。

核心契约：
- 正常离开 = COMMIT；异常离开 = ROLLBACK（多语句原子性，含已执行的前几条）；
- BEGIN IMMEDIATE 立即持写锁（两个 UoW 并发写同一库时第二个等待/超时，不静默丢写）；
- 不建库（库不存在即 UoWError）—— 建表/建库权在 migrations/（ADR-036）。
- 试点对拍：jobs.store.claim_next / recover_stale 已改用 UoW，
  21 条既有 job 测试原样通过（见 test_worker_jobs.py）。
"""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

import pytest

from backend.src.shared.core.uow import SqliteUoW, UoWError


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    p = tmp_path / "uow.db"
    conn = sqlite3.connect(p)
    conn.execute("CREATE TABLE t(id INTEGER PRIMARY KEY, v TEXT)")
    conn.commit()
    conn.close()
    return p


def _rows(db: Path) -> list[tuple]:
    conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        return conn.execute("SELECT id, v FROM t ORDER BY id").fetchall()
    finally:
        conn.close()


class TestSqliteUoW:
    def test_commit_persists_multi_statement(self, db):
        with SqliteUoW(db) as uow:
            uow.execute("INSERT INTO t(v) VALUES ('a')")
            uow.execute("INSERT INTO t(v) VALUES ('b')")
        assert _rows(db) == [(1, "a"), (2, "b")]

    def test_exception_rolls_back_all(self, db):
        with pytest.raises(RuntimeError, match="boom"):
            with SqliteUoW(db) as uow:
                uow.execute("INSERT INTO t(v) VALUES ('a')")
                raise RuntimeError("boom")
        assert _rows(db) == [], "异常必须整体回滚（含已执行的第一条）"

    def test_explicit_rollback(self, db):
        with SqliteUoW(db) as uow:
            uow.execute("INSERT INTO t(v) VALUES ('a')")
            uow.rollback()
        assert _rows(db) == []

    def test_rollback_after_commit_is_noop(self, db):
        with SqliteUoW(db) as uow:
            uow.execute("INSERT INTO t(v) VALUES ('a')")
            uow.commit()
            uow.rollback()  # 已提交，不得再回滚也不得报错
        assert _rows(db) == [(1, "a")]

    def test_missing_db_is_loud(self, tmp_path):
        with pytest.raises(UoWError, match="不存在"):
            with SqliteUoW(tmp_path / "nope.db"):
                pass

    def test_use_without_enter_is_loud(self, db):
        uow = SqliteUoW(db)
        with pytest.raises(UoWError, match="未进入"):
            uow.execute("SELECT 1")

    def test_concurrent_writers_serialize_not_corrupt(self, db):
        """两个 UoW 并发写：IMMEDIATE 锁使写入串行化 —— 两条都落库，无静默丢失。"""
        errors: list[str] = []

        def worker(v: str):
            try:
                with SqliteUoW(db, timeout=10) as uow:
                    uow.execute("INSERT INTO t(v) VALUES (?)", (v,))
            except Exception as exc:  # noqa: BLE001
                errors.append(str(exc))

        t1 = threading.Thread(target=worker, args=("x",))
        t2 = threading.Thread(target=worker, args=("y",))
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        assert not errors, errors
        assert len(_rows(db)) == 2
