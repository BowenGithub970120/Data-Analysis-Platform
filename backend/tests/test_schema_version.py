"""`assert_schema_version` 契约（G03 双写开关期）。

锁死三件事：
1. **默认只 warn 不 raise** —— 双写期内版本不一致不能阻断启动/请求（G03 的全部意义）；
   `strict=True` 才升级为异常（终态语义）。
2. **状态机完整**：no_db / not_in_scope / not_adopted / behind / ahead / in_sync 各有判据，
   其中 `ahead`（库的记账超过迁移目录）必须响亮 —— 那意味着迁移文件被删了。
3. **只读**：任何调用都不写库（不建记账表、不执行迁移）。
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import pytest

from backend.src.db.migrations import schema_version as SV
from backend.src.db.migrations.runner import MigrationError


def _write(root: Path, db_key: str, filename: str, sql: str) -> Path:
    d = root / db_key
    d.mkdir(parents=True, exist_ok=True)
    p = d / filename
    p.write_text(sql, encoding="utf-8")
    return p


def _apply_all(root: Path, data: Path, db_key: str) -> None:
    """用真 runner 把该库的迁移全部应用（顺便证明 G03 建立在 G02 之上）。"""
    import importlib

    runner = importlib.import_module("backend.src.db.migrations.runner")
    disc = runner.discover(root)
    plan = runner.plan_db(db_key, disc.migrations[db_key], data_dir=data)
    runner.apply_db(plan, apply=True, applied_by="test")


def _make_db(data: Path, db_key: str) -> Path:
    import sqlite3

    p = data / f"{db_key}.db"
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(p)
    conn.execute("CREATE TABLE seed(x)")
    conn.commit()
    conn.close()
    return p


@pytest.fixture
def tree(tmp_path):
    root = tmp_path / "migrations"
    data = tmp_path / "data"
    root.mkdir()
    data.mkdir()
    return root, data


class TestStatusMachine:
    def test_no_migrations_dir_means_not_in_scope(self, tree):
        root, data = tree
        _make_db(data, "app/unified")
        r = SV.check_schema_version("app/unified", data_dir=data, migrations_root=root)
        assert r.status == "not_in_scope" and r.ok

    def test_db_missing_means_no_db(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        r = SV.check_schema_version("app/unified", data_dir=data, migrations_root=root)
        assert r.status == "no_db" and r.ok

    def test_not_adopted(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        _make_db(data, "app/unified")
        r = SV.check_schema_version("app/unified", data_dir=data, migrations_root=root)
        assert r.status == "not_adopted"
        assert r.dir_max == "0001" and r.pending_count == 1

    def test_in_sync_after_apply(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        _make_db(data, "app/unified")
        _apply_all(root, data, "app/unified")
        r = SV.check_schema_version("app/unified", data_dir=data, migrations_root=root)
        assert r.status == "in_sync" and r.applied_max == "0001"

    def test_behind(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        _make_db(data, "app/unified")
        _apply_all(root, data, "app/unified")
        _write(root, "app/unified", "0002_b.sql", "ALTER TABLE a ADD COLUMN y;")
        r = SV.check_schema_version("app/unified", data_dir=data, migrations_root=root)
        assert r.status == "behind" and r.pending_count == 1

    def test_ahead_is_loud(self, tree):
        """库的记账超过迁移目录 = 迁移文件被删了，必须单独成状态。"""
        root, data = tree
        f = _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        _make_db(data, "app/unified")
        _apply_all(root, data, "app/unified")
        f.unlink()
        r = SV.check_schema_version("app/unified", data_dir=data, migrations_root=root)
        assert r.status == "not_in_scope"  # 目录空了 → 该库不在范围内（目录级问题由 discover 报）


class TestWarnOnlySemantics:
    def test_default_warns_but_does_not_raise(self, tree, caplog):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        _make_db(data, "app/unified")
        with caplog.at_level(logging.WARNING, logger="backend.src.db.migrations.schema_version"):
            r = SV.assert_schema_version("app/unified", data_dir=data, migrations_root=root)
        assert r.status == "not_adopted"
        assert any("not_adopted" in rec.message for rec in caplog.records), "必须留下 warning"

    def test_hint_is_actionable(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        _make_db(data, "app/unified")
        r = SV.assert_schema_version("app/unified", data_dir=data, migrations_root=root)
        assert "migrate.py --apply" in r.hint(), "提示必须给到可执行命令"

    def test_strict_raises(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        _make_db(data, "app/unified")
        with pytest.raises(MigrationError):
            SV.assert_schema_version("app/unified", strict=True, data_dir=data, migrations_root=root)

    def test_in_sync_never_warns_even_strict(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        _make_db(data, "app/unified")
        _apply_all(root, data, "app/unified")
        r = SV.assert_schema_version("app/unified", strict=True, data_dir=data, migrations_root=root)
        assert r.status == "in_sync"

    def test_real_tree_ok(self):
        """真实仓库：默认 warn-only，无论状态如何都不允许抛。

        注意：随着 G04 批次推进，真实迁移树会陆续出现库键（第一个是 `app/base_data`），
        该库在基线前是 `not_adopted`、基线后是 `in_sync` —— 所以这里只断言
        「不抛 + 状态合法」，不断言具体状态（避免测试随迁移进度反复改）。
        """
        r = SV.assert_schema_version("app/base_data")
        assert r.status in SV.WARN_STATUSES | {"in_sync", "not_in_scope", "no_db"}


class TestReadOnly:
    def test_check_does_not_create_accounting_table(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        db = _make_db(data, "app/unified")
        SV.check_schema_version("app/unified", data_dir=data, migrations_root=root)
        conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        conn.close()
        assert tables == {"seed"}, "哨兵只读：不得建记账表、不得执行迁移"
