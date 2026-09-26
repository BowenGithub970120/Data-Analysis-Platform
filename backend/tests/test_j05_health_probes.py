"""J05 健康探针的契约测试（只读性 / 判据真的会触发 / 采不到时不编数字）。

为什么要有这些测试：判据模块是「7 天观察」里唯一负责下结论的东西。
它要是静默失灵（连不上库却返回全绿），用户会拿一份假绿灯去看 7 天 ——
比没有报告更糟。所以三条契约必须锁死：

1. **只读**：连接必须是 ``mode=ro``，任何写都失败；
2. **会报警**：注入孤儿 / 积压 / 多认领者后，``rollback_now`` 必须为 True；
3. **采不到就说采不到**：库不存在时 ``errors`` 有原因、``available=False``，
   绝不用 0 假装健康。

测试库一律在 ``data/_tmp/`` 下（db_layout_check 豁免该目录）。
"""

from __future__ import annotations

import shutil
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.dont_write_bytecode = True

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from backend.scripts.j05_health_probes import (  # noqa: E402
    SEV_ROLLBACK,
    check_drift,
    collect_baseline,
    connect_readonly,
    parse_ts,
    probe_logs,
    render_report,
)

_SRC_DB = _ROOT / "data" / "scheduler" / "scheduler.db"
_TMP_DIR = _ROOT / "data" / "_tmp"


@pytest.fixture()
def scratch_db(tmp_path: Path) -> Path:
    """复制一份真库结构的临时库（db_layout_check 豁免 data/_tmp）。"""
    _TMP_DIR.mkdir(parents=True, exist_ok=True)
    dst = _TMP_DIR / f"j05_probe_test_{abs(hash(tmp_path)) % 10**8}.db"
    if dst.exists():
        dst.unlink()
    if _SRC_DB.exists():
        shutil.copy2(_SRC_DB, dst)
    else:  # pragma: no cover - 真库缺失时降级为最小同构建表
        conn = sqlite3.connect(dst)
        conn.execute(
            "CREATE TABLE worker_jobs (id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "idempotency_key TEXT NOT NULL, job_type TEXT NOT NULL, payload TEXT NOT NULL DEFAULT '{}', "
            "status TEXT NOT NULL DEFAULT 'pending', priority INTEGER NOT NULL DEFAULT 5, "
            "attempts INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL DEFAULT 3, "
            "claimed_by TEXT, claimed_at TEXT, finished_at TEXT, result TEXT, error TEXT, "
            "created_at TEXT NOT NULL, updated_at TEXT NOT NULL)"
        )
        conn.execute("CREATE UNIQUE INDEX uq_worker_jobs_idempotency ON worker_jobs(idempotency_key)")
        conn.execute("CREATE INDEX idx_worker_jobs_status ON worker_jobs(status, priority, created_at)")
        conn.commit()
        conn.close()
    yield dst
    for suffix in ("", "-wal", "-shm"):
        f = Path(str(dst) + suffix)
        if f.exists():
            f.unlink()


def _seed(conn: sqlite3.Connection, rows: list[tuple]) -> None:
    conn.executemany(
        "INSERT INTO worker_jobs "
        "(idempotency_key, job_type, payload, status, priority, attempts, max_attempts, "
        " claimed_by, claimed_at, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        rows,
    )
    conn.commit()


def test_connect_readonly_rejects_writes(scratch_db: Path) -> None:
    """契约 1：探针连接必须写不进去。"""
    conn = connect_readonly(scratch_db)
    try:
        with pytest.raises(sqlite3.Error):
            conn.execute(
                "INSERT INTO worker_jobs (idempotency_key, job_type, payload, status, created_at, updated_at) "
                "VALUES ('x','ping','{}','pending','t','t')"
            )
    finally:
        conn.close()


def test_collect_baseline_reports_structure(scratch_db: Path) -> None:
    """空库基线：结构齐全、无缺列、无索引问题、0 行。"""
    base = collect_baseline(db_path=scratch_db, logs_db_path=_TMP_DIR / "no_such_logs.db", include_processes=False)
    assert base["errors"] == [], base["errors"]
    assert base["schema"]["worker_jobs_exists"] is True
    assert base["schema"]["missing_columns"] == []
    assert base["schema"]["index_issues"] == []
    assert base["jobs"]["total"] == 0
    # 采不到 logs.db 就必须说采不到，不得用 0 假装健康
    assert base["logs"]["available"] is False
    assert base["logs"]["reason"]


def test_check_drift_clean_db_is_not_rollback(scratch_db: Path) -> None:
    """干净库不得报回滚（否则判据是噪音）。"""
    base = collect_baseline(db_path=scratch_db, logs_db_path=_TMP_DIR / "no_such_logs.db", include_processes=False)
    drift = check_drift(baseline=base, state={})
    rollback_checks = [c for c in drift["checks"] if c["severity"] == SEV_ROLLBACK]
    assert rollback_checks == [], [c["metric"] for c in rollback_checks]


def test_check_drift_fires_on_orphans_and_backlog(scratch_db: Path) -> None:
    """契约 2：孤儿成规模 + 积压老化 → 立刻回滚。"""
    now = datetime.now(timezone.utc)
    old = (now - timedelta(minutes=45)).isoformat(timespec="seconds")
    ancient = (now - timedelta(minutes=150)).isoformat(timespec="seconds")
    conn = sqlite3.connect(scratch_db)
    try:
        _seed(
            conn,
            [(f"k-orphan-{i}", "ping", "{}", "claimed", 5, 1, 3, "worker-main", old, old, old) for i in range(6)]
            + [
                ("k-other-claimer", "ping", "{}", "claimed", 5, 1, 3, "api-999", old, old, old),
                ("k-old-pending", "ping", "{}", "pending", 5, 0, 3, None, None, ancient, ancient),
            ],
        )
    finally:
        conn.close()

    base = collect_baseline(db_path=scratch_db, logs_db_path=_TMP_DIR / "no_such_logs.db", include_processes=False)
    drift = check_drift(baseline=base, state={})
    assert drift["rollback_now"] is True
    fired = {c["metric"] for c in drift["checks"] if c["severity"] == SEV_ROLLBACK}
    assert any("孤儿" in m for m in fired), fired
    assert any("最老 pending" in m for m in fired), fired
    # 多认领者应当被标出来（不是回滚级，但要排查）
    claimers = next(c for c in drift["checks"] if "活跃认领者" in c["metric"])
    assert claimers["value"] == ["api-999", "worker-main"]


def test_probe_logs_missing_db_is_explicit() -> None:
    """契约 3：logs.db 不存在时 available=False 且给出原因。"""
    out = probe_logs(_TMP_DIR / "definitely_missing_logs.db")
    assert out["available"] is False
    assert "不存在" in (out["reason"] or "")


def test_parse_ts_handles_mixed_formats() -> None:
    """system_logs.created_at 本地/UTC 混杂 —— 解析必须容错且标记有损。"""
    assert parse_ts("2026-09-26T11:59:02Z") is not None
    assert parse_ts("2026-09-26T19:59:02.123456") is not None
    assert parse_ts("") is None
    assert parse_ts(None) is None
    assert parse_ts("not-a-timestamp") is None


def test_render_report_contains_sections(scratch_db: Path) -> None:
    """报告必须包含「未采集」可见的痕迹 —— 用户要能一眼看出哪些数没采到。"""
    base = collect_baseline(db_path=scratch_db, logs_db_path=_TMP_DIR / "no_such_logs.db", include_processes=False)
    text = render_report(base, check_drift(baseline=base, state={}))
    assert "=== J05 健康探针报告 ===" in text
    assert "-- 结构 --" in text
    assert "-- 漂移判定 --" in text
    assert "未采集" in text or "不可读" in text or "不存在" in text
