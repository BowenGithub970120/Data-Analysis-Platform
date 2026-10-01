"""C3 试点：datacenter 内联 DDL 已收口至 migrations/app/datacenter。

验证：
  - 移除 app 内联 CREATE TABLE 后，schema 完全由 migration 0001_init.sql 拥有
  - 对空库 apply 迁移后，3 张表 + 5 个索引齐备
  - schema_migrations 记账正确（迁移被记录）
  - 迁移后的库上可做功能级 round-trip（证明收口不破坏 schema 兼容性）

不触碰任何线上库；用 tmp_path 建空 datacenter.db，经 runner API 真实 apply。
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

REPO_BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_BACKEND))

from backend.src.db.migrations.runner import (  # noqa: E402
    apply_db,
    db_key_to_path,
    discover,
    plan_db,
)

DATA_CENTER_DB_KEY = "app/datacenter"
MIGRATIONS_ROOT = REPO_BACKEND / "src" / "db" / "migrations"

EXPECTED_TABLES = {"data_sources", "data_tables", "data_sync_tasks"}
EXPECTED_INDEXES = {
    "idx_sources_owner",
    "idx_sources_name",
    "idx_tables_source",
    "idx_tasks_source",
    "idx_tasks_status",
}


def _apply_datacenter_migration(tmp_data_dir: Path) -> Path:
    """用 runner 真实 apply datacenter 迁移到临时库，返回 db 路径。"""
    db_path = db_key_to_path(DATA_CENTER_DB_KEY, data_dir=tmp_data_dir)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db_path.touch()  # runner 不自动建库，先放一个空文件

    discovery = discover(MIGRATIONS_ROOT)
    assert DATA_CENTER_DB_KEY in discovery.migrations, "datacenter 迁移缺失"

    plan = plan_db(
        DATA_CENTER_DB_KEY,
        discovery.migrations[DATA_CENTER_DB_KEY],
        data_dir=tmp_data_dir,
    )
    assert not plan.issues, f"迁移计划有问题：{plan.issues}"
    assert plan.pending, "没有待应用的迁移（预期应有 0001）"

    apply_db(plan, apply=True, applied_by="test")
    return db_path


def test_datacenter_schema_owned_by_migration(tmp_path: Path) -> None:
    db_path = _apply_datacenter_migration(tmp_path)
    conn = sqlite3.connect(db_path)
    try:
        tables = {
            r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        }
        assert tables >= EXPECTED_TABLES, f"缺失表：{EXPECTED_TABLES - tables}"

        idx = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'idx_%'")}
        assert idx >= EXPECTED_INDEXES, f"缺失索引：{EXPECTED_INDEXES - idx}"

        applied = {r[0] for r in conn.execute("SELECT version FROM schema_migrations")}
        assert "0001" in applied
    finally:
        conn.close()


def test_datacenter_functional_roundtrip_on_migrated_db(tmp_path: Path) -> None:
    """迁移后库支持仓储期望的表/列（与内联 DDL 等价的 schema 兼容性）。"""
    db_path = _apply_datacenter_migration(tmp_path)
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "INSERT INTO data_sources "
            "(id, name, type, config, description, ownerId, isActive, lastSyncTime, createTime, updateTime) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                "s1",
                "src1",
                "db",
                None,
                "desc",
                "owner1",
                1,
                None,
                "2026-01-01T00:00:00",
                "2026-01-01T00:00:00",
            ),
        )
        conn.commit()

        row = conn.execute("SELECT id, name, ownerId FROM data_sources WHERE ownerId = ?", ("owner1",)).fetchone()
        assert row == ("s1", "src1", "owner1")

        cnt = conn.execute("SELECT COUNT(*) FROM data_sources WHERE ownerId = ?", ("owner1",)).fetchone()[0]
        assert cnt == 1

        # 索引可用（覆盖索引查询不报错）
        by_name = conn.execute("SELECT COUNT(*) FROM data_sources WHERE name = ?", ("src1",)).fetchone()[0]
        assert by_name == 1
    finally:
        conn.close()
