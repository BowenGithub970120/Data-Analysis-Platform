"""Q3 fetch_state v2 公共层冒烟测试（Path A 洁净改造验证）。

不依赖真实生产库 / 网络：在临时库上验证
- 迁移文件 ``0002_fetch_state_v2.sql`` 能建出 ``fetch_state_v2`` 表；
- ``write_fetch_state_v2(db_path, ...)`` 经 UoW 自提交，写入 v2 行；
- ``migrate_fetch_state(db_path)`` 幂等把 v1 fetch_state 拷贝进 v2，且原样保留 v1 表
  （不 DROP、不 RENAME），重复调用不产生重复行。
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from backend.src.apps.crawler.cattle_global.infrastructure.state_store import (
    migrate_fetch_state,
    write_fetch_state_v2,
)
from backend.src.shared.core.paths import PROJECT_ROOT

# 借 migrations/ 的建表 SQL 在临时库上建 fetch_state_v2（不自己算跨 app 路径，
# 改走 shared.core.paths.PROJECT_ROOT，规避架构门禁「路径推算·越界」）。
_MIGRATION_SQL = (
    PROJECT_ROOT
    / "backend"
    / "src"
    / "db"
    / "migrations"
    / "cattle_global"
    / "cattle_argentina"
    / "0002_fetch_state_v2.sql"
)


def _apply_migration(db_path: Path) -> None:
    sql = _MIGRATION_SQL.read_text(encoding="utf-8")
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        for stmt in sql.split(";"):
            if stmt.strip():
                conn.execute(stmt)
        conn.execute("COMMIT")
    finally:
        conn.close()


def test_write_fetch_state_v2_uses_uow(tmp_path: Path) -> None:
    db_path = tmp_path / "smoke.db"
    db_path.write_bytes(b"")  # 空库
    _apply_migration(db_path)

    write_fetch_state_v2(
        str(db_path),
        "argentina_ipcva",
        report_id="ipcva_consumer_prices",
        from_date="2026-01-01",
        to_date="2026-01-01",
        completed=1,
        row_count=42,
        last_data_date="2026-01-01",
    )

    conn = sqlite3.connect(db_path)
    try:
        row = conn.execute(
            "SELECT source, report_id, from_date, to_date, completed, row_count, last_data_date FROM fetch_state_v2"
        ).fetchone()
    finally:
        conn.close()

    assert row is not None, "fetch_state_v2 行应已写入"
    assert row[0] == "argentina_ipcva"
    assert row[1] == "ipcva_consumer_prices"
    assert row[4] == 1
    assert row[5] == 42


def test_migrate_fetch_state_idempotent_keeps_v1(tmp_path: Path) -> None:
    db_path = tmp_path / "migrate.db"
    db_path.write_bytes(b"")
    # 建 v1 fetch_state（旧 schema）并放两行
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "CREATE TABLE fetch_state ("
            "source TEXT, dataset TEXT, slice_key TEXT, completed INTEGER DEFAULT 0, "
            "row_count INTEGER DEFAULT 0, updated_at TEXT, last_data_date TEXT DEFAULT '')"
        )
        conn.execute(
            "INSERT INTO fetch_state VALUES (?,?,?,?,?,?,?)",
            ("argentina_mag", "mag_entrada", "latest", 1, 10, "2026-01-01", "2026-01-01"),
        )
        conn.execute(
            "INSERT INTO fetch_state VALUES (?,?,?,?,?,?,?)",
            ("argentina_mag", "mag_salida", "latest", 1, 7, "2026-01-02", "2026-01-02"),
        )
        conn.commit()
    finally:
        conn.close()

    _apply_migration(db_path)

    # 第一次迁移
    migrate_fetch_state(str(db_path))
    # 第二次迁移（幂等，不应重复拷贝出更多行）
    migrate_fetch_state(str(db_path))

    conn = sqlite3.connect(db_path)
    try:
        v2_rows = conn.execute("SELECT source, report_id, completed, row_count FROM fetch_state_v2").fetchall()
        v1_rows = conn.execute("SELECT source, dataset FROM fetch_state").fetchall()
        v1_exists = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='fetch_state'").fetchone()
    finally:
        conn.close()

    assert v1_exists is not None, "v1 fetch_state 表应原样保留（不 DROP）"
    assert len(v1_rows) == 2, "v1 行数不应变化"
    assert len(v2_rows) == 2, "v2 应恰好拷贝 2 行（幂等，无重复）"
    assert v2_rows[0][1] == "mag_entrada"
    assert v2_rows[0][3] == 10
