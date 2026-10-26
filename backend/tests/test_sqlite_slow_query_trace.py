"""C13：慢 SQL 逐语句计时（install_slow_query_trace）的接通与指标验证。

背景：metrics.py 早已写好 install_slow_query_trace / record_slow_query，但一直
是"已写好未接线"的死代码——只有 crawler 的 connection_factory 单独接了。本测试
验证两件事：
  1. 全局插桩（sqlite_instrumentation）在 SQL_SLOW_QUERY_TRACE=1 时会对新连接
     调用 install_slow_query_trace（把死代码真正用起来，覆盖非 crawler 读路径）；
     默认（无该环境变量）不装，保持零开销。
  2. install_slow_query_trace 本身会按阈值把间隔超时的慢语句计入 sql_slow_query_total。
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
import time
from pathlib import Path

import pytest

from backend.src.shared.core import metrics as metrics_mod
from backend.src.shared.core import sqlite_instrumentation as c02b


@pytest.fixture
def reset_c02b():
    """还原进程级 sqlite3.connect 与本模块 idempotent 标志，避免污染其它测试。"""
    saved = sqlite3.connect
    saved_installed = c02b._installed
    yield
    sqlite3.connect = saved
    c02b._installed = saved_installed


def _tmp_db(name: str) -> str:
    d = tempfile.mkdtemp()
    return str(Path(d) / name)


def _cleanup(db: str) -> None:
    for s in ("", "-wal", "-shm"):
        try:
            os.remove(db + s)
        except OSError:
            pass


def test_trace_installed_when_flag_set(monkeypatch, reset_c02b):
    """SQL_SLOW_QUERY_TRACE=1 时，新连接应被装上慢 SQL trace。"""
    # install() 读 settings 单例，setenv 对单例无效，须直接 patch 字段
    from backend.src.shared.core.config import settings

    monkeypatch.setattr(settings, "SQL_SLOW_QUERY_TRACE", True)
    monkeypatch.setattr(settings, "SQLITE_INSTRUMENTATION_ENABLED", True)
    sentinel = {"called": []}
    monkeypatch.setattr(
        metrics_mod,
        "install_slow_query_trace",
        lambda conn, db_path: sentinel["called"].append((conn, db_path)),
    )
    c02b.uninstall()
    assert c02b.install() is True
    db = _tmp_db("c13_trace.db")
    conn = sqlite3.connect(db)
    try:
        assert sentinel["called"], "SQL_SLOW_QUERY_TRACE=1 时应调用 install_slow_query_trace"
    finally:
        conn.close()
        _cleanup(db)


def test_trace_not_installed_by_default(monkeypatch, reset_c02b):
    """不设置开关时不应安装慢 SQL trace（保留零开销默认值）。"""
    monkeypatch.delenv("SQL_SLOW_QUERY_TRACE", raising=False)
    monkeypatch.setenv("SQLITE_INSTRUMENTATION", "1")
    sentinel = {"called": []}
    monkeypatch.setattr(
        metrics_mod,
        "install_slow_query_trace",
        lambda conn, db_path: sentinel["called"].append((conn, db_path)),
    )
    c02b.uninstall()
    assert c02b.install() is True
    db = _tmp_db("c13_notrace.db")
    conn = sqlite3.connect(db)
    try:
        assert not sentinel["called"], "默认不应安装慢 SQL trace"
    finally:
        conn.close()
        _cleanup(db)


def test_slow_query_metric_increments():
    """两条语句间隔超过阈值（0.5s）应被计入 sql_slow_query_total。"""
    db = _tmp_db("c13_metric.db")
    conn = sqlite3.connect(db)
    try:
        metrics_mod.install_slow_query_trace(conn, db)
        conn.execute("CREATE TABLE t(id INTEGER)")
        time.sleep(0.6)  # 超过 SLOW_QUERY_THRESHOLD_SECONDS=0.5
        conn.execute("INSERT INTO t VALUES (1)")

        label = Path(db).name
        value = None
        for sample in metrics_mod.DB_SLOW_QUERY_TOTAL.collect():
            for s in sample.samples:
                if s.labels.get("db") == label:
                    value = s.value
        assert value is not None and value >= 1, "间隔超阈值的慢语句应计入 sql_slow_query_total"
    finally:
        conn.close()
        _cleanup(db)
