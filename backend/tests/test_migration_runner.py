"""迁移 runner 契约（G02 / ADR-036）。

测的是**造壳本身的正确性**，不是"迁移了多少张表"（那个数还是 0，业务代码一行没改）。
所以重点在四类性质：

1. **默认 no-op**：dry-run 时一个字节都不写；没有待应用迁移时连记账表都不建。
2. **原子性**：迁移失败必须整体回滚 —— 不能出现「表建好了但没记账」或反过来。
3. **不可变历史**：已应用的迁移被改动（校验和不一致）必须报错，而不是"当作有更新"。
4. **库键消歧**：`unified.db` / `cattle_fao.db` 这些同名库必须各走各的目录，
   否则一个库的 DDL 会打到另一个库上（这是本项目已实证过的踩坑类型）。
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from backend.src.db.migrations import runner as R


def _write(root: Path, db_key: str, filename: str, sql: str) -> Path:
    d = root / db_key
    d.mkdir(parents=True, exist_ok=True)
    p = d / filename
    p.write_text(sql, encoding="utf-8")
    return p


def _make_db(data_dir: Path, db_key: str) -> Path:
    p = data_dir / f"{db_key}.db"
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(p)
    conn.execute("CREATE TABLE seed(x INTEGER)")
    conn.commit()
    conn.close()
    return p


def _tables(db_path: Path) -> set[str]:
    conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    try:
        return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        conn.close()


@pytest.fixture
def tree(tmp_path):
    """临时迁移树 + 临时数据目录（绝不碰生产 data/）。"""
    root = tmp_path / "migrations"
    data = tmp_path / "data"
    root.mkdir()
    data.mkdir()
    return root, data


class TestConvention:
    @pytest.mark.parametrize("name", ["0001_init.sql", "0042_add_fetch_state.sql", "0100_a1_b2.sql"])
    def test_valid_names(self, name):
        assert R.FILENAME_RE.match(name)

    @pytest.mark.parametrize(
        "name",
        ["1_init.sql", "0001_Init.sql", "0001-init.sql", "0001_init.SQL", "init.sql", "0001_.sql"],
    )
    def test_invalid_names(self, name):
        assert not R.FILENAME_RE.match(name)

    def test_db_key_roundtrip_mirrors_data_layout(self, tmp_path):
        data = tmp_path / "data"
        keys = ["app/unified", "cattle_global/unified", "cattle_fao", "cattle_global/cattle_fao"]
        for k in keys:
            p = R.db_key_to_path(k, data)
            assert R.path_to_db_key(p, data) == k
        # 关键性质：同名库不同键 → 不同路径（这正是消歧要保证的）
        assert R.db_key_to_path("cattle_fao", data) != R.db_key_to_path("cattle_global/cattle_fao", data)

    def test_checksum_ignores_line_endings(self):
        """仓库存 LF、Windows 工作区是 CRLF —— 不归一化会让校验和天天报假警。"""
        assert R.checksum_of("SELECT 1;\nSELECT 2;\n") == R.checksum_of("SELECT 1;\r\nSELECT 2;\r\n")


class TestDiscover:
    def test_empty_tree_is_not_an_error(self, tree):
        root, _ = tree
        found, issues = R.discover(root)
        assert found == {} and issues == []

    def test_missing_tree_is_reported(self, tmp_path):
        found, issues = R.discover(tmp_path / "nope")
        assert found == {} and issues and "不存在" in issues[0]

    def test_sql_at_root_is_reported(self, tree):
        root, _ = tree
        (root / "0001_oops.sql").write_text("CREATE TABLE a(x);", encoding="utf-8")
        found, issues = R.discover(root)
        assert found == {} and any("子目录" in i for i in issues)

    def test_bad_filename_is_reported_not_skipped(self, tree):
        root, _ = tree
        _write(root, "app/unified", "1_bad.sql", "CREATE TABLE a(x);")
        found, issues = R.discover(root)
        assert found == {} and any("文件名不合约定" in i for i in issues)

    def test_empty_file_and_dupe_version_are_reported(self, tree):
        root, _ = tree
        _write(root, "app/unified", "0001_a.sql", "   \n")
        _write(root, "app/unified", "0002_b.sql", "CREATE TABLE b(x);")
        _write(root, "app/unified", "0002_c.sql", "CREATE TABLE c(x);")
        found, issues = R.discover(root)
        assert any("空文件" in i for i in issues)
        assert any("版本号重复" in i for i in issues)
        # 空文件不进列表，重复版本号只报错不消失（否则会静默漏掉一个迁移）
        assert [m.path.name for m in found["app/unified"]] == ["0002_b.sql", "0002_c.sql"]

    def test_two_same_named_dbs_keep_separate_keys(self, tree):
        """同名库必须落在两个键下 —— 否则一个库的 DDL 会打到另一个库。"""
        root, _ = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        _write(root, "cattle_global/unified", "0001_b.sql", "CREATE TABLE b(x);")
        found, issues = R.discover(root)
        assert issues == []
        assert set(found) == {"app/unified", "cattle_global/unified"}

    def test_real_tree_is_empty_and_clean(self):
        """G02 阶段真实迁移树里还没有迁移文件（G04 才分批迁）。"""
        found, issues = R.discover()
        assert issues == []
        assert found == {}


class TestForbiddenStatements:
    @pytest.mark.parametrize("stmt", ["BEGIN IMMEDIATE;", "COMMIT;", "ROLLBACK;", "PRAGMA journal_mode=WAL;"])
    def test_transaction_and_pragma_rejected(self, stmt, tree):
        root, _ = tree
        _write(root, "app/unified", "0001_a.sql", f"{stmt}\nCREATE TABLE a(x);")
        found, _ = R.discover(root)
        plan = R.plan_db("app/unified", found["app/unified"], data_dir=tree[1])
        assert any("事务由 runner 独占" in i for i in plan.issues)

    def test_plain_ddl_is_accepted(self, tree):
        root, _ = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x INTEGER);\nCREATE INDEX i ON a(x);")
        found, _ = R.discover(root)
        plan = R.plan_db("app/unified", found["app/unified"], data_dir=tree[1])
        assert not any("事务" in i for i in plan.issues), plan.issues
        assert [m.version for m in plan.pending] == ["0001"]

    def test_missing_trailing_semicolon_is_tolerated(self, tree):
        """最后一条语句没分号不能炸 —— 否则 COMMIT 会被解析成同一条未完成语句的一部分。"""
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x)")
        db = _make_db(data, "app/unified")
        found, _ = R.discover(root)
        R.apply_db(R.plan_db("app/unified", found["app/unified"], data_dir=data), apply=True)
        assert "a" in _tables(db)


class TestDryRunWritesNothing:
    def test_no_db_means_issue_and_no_write(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        found, _ = R.discover(root)
        plan = R.plan_db("app/unified", found["app/unified"], data_dir=data)
        assert not plan.ok and any("库不存在" in i for i in plan.issues)
        R.apply_db(plan, apply=True)
        assert not (data / "app/unified.db").exists(), "绝不允许自动建库"

    def test_dry_run_does_not_touch_db(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        db = _make_db(data, "app/unified")
        found, _ = R.discover(root)
        plan = R.plan_db("app/unified", found["app/unified"], data_dir=data)
        assert plan.pending and plan.ok

        R.apply_db(plan, apply=False)
        assert _tables(db) == {"seed"}, "dry-run 不得建表，也不得建记账表"

    def test_apply_skipped_when_plan_has_issues(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "PRAGMA foreign_keys=ON;\nCREATE TABLE a(x);")
        db = _make_db(data, "app/unified")
        found, _ = R.discover(root)
        plan = R.plan_db("app/unified", found["app/unified"], data_dir=data)
        assert not plan.ok
        R.apply_db(plan, apply=True)
        assert _tables(db) == {"seed"}


class TestApply:
    def test_apply_creates_tables_and_records(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        _write(root, "app/unified", "0002_b.sql", "ALTER TABLE a ADD COLUMN y;")
        db = _make_db(data, "app/unified")
        found, _ = R.discover(root)
        plan = R.plan_db("app/unified", found["app/unified"], data_dir=data)

        R.apply_db(plan, apply=True, applied_by="test")
        assert {"seed", "a", R.ACCOUNTING_TABLE} <= _tables(db)

        conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
        rows = conn.execute(f"SELECT version, name, applied_by FROM {R.ACCOUNTING_TABLE} ORDER BY version").fetchall()
        cols = [r[1] for r in conn.execute("PRAGMA table_info(a)")]
        conn.close()
        assert rows == [("0001", "a", "test"), ("0002", "b", "test")]
        assert cols == ["x", "y"], "第二个迁移的 ALTER 必须生效"

    def test_second_run_is_idempotent(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        db = _make_db(data, "app/unified")
        found, _ = R.discover(root)

        R.apply_db(R.plan_db("app/unified", found["app/unified"], data_dir=data), apply=True)
        plan2 = R.plan_db("app/unified", found["app/unified"], data_dir=data)
        assert plan2.pending == [], "第二次跑不应有待应用迁移"
        R.apply_db(plan2, apply=True)
        assert _tables(db) == {"seed", "a", R.ACCOUNTING_TABLE}

    def test_failure_rolls_back_everything(self, tree):
        """原子性：中途失败不得留下半成品表，也不得记账。"""
        root, data = tree
        _write(
            root,
            "app/unified",
            "0001_bad.sql",
            "CREATE TABLE good(x);\nCREATE TABLE good(x);",  # 第二句必然失败
        )
        db = _make_db(data, "app/unified")
        found, _ = R.discover(root)
        plan = R.plan_db("app/unified", found["app/unified"], data_dir=data)

        with pytest.raises(sqlite3.OperationalError):
            R.apply_db(plan, apply=True)

        assert _tables(db) == {"seed", R.ACCOUNTING_TABLE}, "失败的迁移必须整体回滚"
        conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
        n = conn.execute(f"SELECT COUNT(*) FROM {R.ACCOUNTING_TABLE}").fetchone()[0]
        conn.close()
        assert n == 0, "失败的迁移不得留下记账"

    def test_modified_applied_migration_is_rejected(self, tree):
        root, data = tree
        f = _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        _make_db(data, "app/unified")
        found, _ = R.discover(root)
        R.apply_db(R.plan_db("app/unified", found["app/unified"], data_dir=data), apply=True)

        f.write_text("CREATE TABLE a(x, y);", encoding="utf-8")
        found2, _ = R.discover(root)
        plan = R.plan_db("app/unified", found2["app/unified"], data_dir=data)
        assert not plan.ok
        assert any("不可变" in i for i in plan.issues)


class TestNoAutoWiring:
    def test_runner_is_not_referenced_by_boot_path(self):
        """自动迁移是禁止的：启动路径不得引用 runner。"""
        assert R.check_not_auto_wired() == []


class TestCli:
    def test_status_on_empty_tree_exits_zero(self, tree, capsys):
        root, data = tree
        rc = R.main(["--status", "--migrations-root", str(root), "--data-dir", str(data)])
        assert rc == 0
        assert "还没有任何迁移文件" in capsys.readouterr().out

    def test_cli_dry_run_then_apply_end_to_end(self, tree, capsys):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        db = _make_db(data, "app/unified")

        assert R.main(["--migrations-root", str(root), "--data-dir", str(data)]) == 0
        assert _tables(db) == {"seed"}, "不带 --apply 必须一个字节都不写"

        rc = R.main(["--apply", "--db", "app/unified", "--migrations-root", str(root), "--data-dir", str(data)])
        assert rc == 0
        assert "a" in _tables(db)

    def test_cli_rejects_path_escape(self, tree, capsys):
        root, data = tree
        assert R.main(["--db", "../etc", "--migrations-root", str(root), "--data-dir", str(data)]) == 2
        assert "非法库键" in capsys.readouterr().out

    def test_cli_rejects_unknown_key(self, tree, capsys):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        assert R.main(["--db", "app/other", "--migrations-root", str(root), "--data-dir", str(data)]) == 2
        assert "没有这个库键" in capsys.readouterr().out
