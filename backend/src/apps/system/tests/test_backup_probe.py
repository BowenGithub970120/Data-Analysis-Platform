"""backup_probe 与 backup_replay_drill 的单元测试

不依赖线上数据，全部在临时目录构造 .db 完成。
"""

import sqlite3
from pathlib import Path

from backend.scripts.backup_replay_drill import run_drill
from backend.src.apps.system.infrastructure.backup_probe import compute_backup_freshness


def _make_db(path: Path, rows: int = 3) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(path)) as conn:
        conn.execute("CREATE TABLE t(id INTEGER PRIMARY KEY, v TEXT)")
        conn.executemany("INSERT INTO t(v) VALUES (?)", [(f"r{i}",) for i in range(rows)])
        conn.commit()


def test_missing_backup_dir_is_unknown(tmp_path: Path):
    result = compute_backup_freshness(backup_dir=tmp_path / "nope", rpo_hours=24)
    assert result["status"] == "unknown"
    assert result["reason"] == "backup_dir_missing"
    assert result["db_count"] == 0
    assert result["within_rpo"] is None


def test_empty_backup_dir_is_unknown(tmp_path: Path):
    (tmp_path / "empty").mkdir()
    result = compute_backup_freshness(backup_dir=tmp_path / "empty", rpo_hours=24)
    assert result["status"] == "unknown"
    assert result["reason"] == "no_db_backup"


def test_fresh_backup_is_ok(tmp_path: Path):
    _make_db(tmp_path / "a.db")
    result = compute_backup_freshness(backup_dir=tmp_path, rpo_hours=24)
    assert result["status"] == "ok"
    assert result["within_rpo"] is True
    assert result["db_count"] == 1
    assert result["latest_backup_age_hours"] is not None


def test_stale_backup_is_degraded(tmp_path: Path, monkeypatch):
    _make_db(tmp_path / "a.db")
    # 把文件 mtime 推到 48h 前，制造过期
    old = (tmp_path / "a.db").stat().st_mtime - 48 * 3600
    import os

    os.utime(tmp_path / "a.db", (old, old))
    result = compute_backup_freshness(backup_dir=tmp_path, rpo_hours=24)
    assert result["status"] == "degraded"
    assert result["within_rpo"] is False
    assert result["reason"] == "backup_stale"


def test_run_drill_verify_in_place(tmp_path: Path):
    _make_db(tmp_path / "x.db", rows=5)
    report = run_drill([str(tmp_path)], replay=False)
    assert report["mode"] == "verify_in_place"
    assert report["ok"] is True
    assert report["db_count"] == 1
    assert report["verified"] == 1
    assert report["failures"] == []


def test_run_drill_replay(tmp_path: Path):
    _make_db(tmp_path / "x.db", rows=2)
    report = run_drill([str(tmp_path)], replay=True)
    assert report["mode"] == "replay"
    assert report["ok"] is True
    assert report["verified"] == 1
    # replay 会复制到临时目录，total_bytes > 0
    assert report["total_bytes"] > 0
    # replay 模式下 run_drill 会报告临时目录（清理由 main 负责）
    assert "temp_dir" in report
    import shutil as _sh

    _sh.rmtree(report["temp_dir"], ignore_errors=True)


def test_run_drill_corrupt_db_detected(tmp_path: Path):
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"this is not a sqlite database at all")
    report = run_drill([str(tmp_path)], replay=False)
    assert report["ok"] is False
    assert report["verified"] == 0
    assert any(f["stage"] == "verify" for f in report["failures"])


def test_run_drill_no_sources(tmp_path: Path):
    report = run_drill([str(tmp_path / "ghost")], replay=False)
    assert report["ok"] is False
    assert report["error"] == "no_db_files"
