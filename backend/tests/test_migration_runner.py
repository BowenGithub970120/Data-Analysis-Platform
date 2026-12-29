"""迁移 runner 契约（G02 / ADR-036，安全审计 MUST-08~17）。

测的是**造壳本身的正确性**，不是"迁移了多少张表"（那个数还是 0，业务代码一行没改）。
重点在六类性质：

1. **默认 no-op**：dry-run 时一个字节都不写；没有待应用迁移时连记账表都不建。
2. **原子性**：迁移失败必须整体回滚（SQLite 的 DDL 可回滚）—— 不能出现「表建好了但没记账」。
3. **不可变历史**：已应用的迁移被改动（校验和不一致）必须报错，而不是"当作有更新"。
4. **目标库消歧**：`unified.db` / `cattle_fao.db` 等 5 组同名库必须各走各的目录；
   `--db` 只收路径、拒绝仅有文件名（MUST-09）。
5. **锁内复检**：拿到写锁后再读记账表，消掉"计划时未应用、执行时已应用"的 TOCTOU 窗口（MUST-11）。
6. **语句与路径防护**：denylist（PRAGMA/VACUUM/ATTACH/DETACH/事务控制）+ 符号链接拒绝（MUST-15/16）。
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from backend.src.db.migrations import runner as R

#: 允许「迁移已就绪、但库文件按需创建」的库键（只放经评审的例外）。
#:
#: app/crawl_tasks：crawler 仓储的 SQLiteCrawlTaskRepository._ensure_schema() 在
#: **首次取连接时**才读这份迁移建表（迁移注释即「库文件按需创建，启动期不建库」），
#: 所以本机可能长期没有 data/app/crawl_tasks.db —— 这是设计而非映射断裂。
#: 其余库键仍必须映射到真实库，用来发现「库被移走/改名而迁移树没跟上」。
LAZY_CREATED_DB_KEYS = frozenset({"app/crawl_tasks"})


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


def _rows(db_path: Path, sql: str) -> list[tuple]:
    conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    try:
        return conn.execute(sql).fetchall()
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


def _plan(root: Path, data: Path, db_key: str = "app/unified") -> R.DbPlan:
    disc = R.discover(root)
    return R.plan_db(db_key, disc.migrations[db_key], data_dir=data)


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
        for k in ["app/unified", "cattle_global/unified", "cattle_fao", "cattle_global/cattle_fao"]:
            assert R.path_to_db_key(R.db_key_to_path(k, data), data) == k
        # 关键性质：同名库不同键 → 不同路径（这正是消歧要保证的）
        assert R.db_key_to_path("cattle_fao", data) != R.db_key_to_path("cattle_global/cattle_fao", data)

    def test_checksum_is_full_sha256_and_ignores_line_endings(self):
        c = R.checksum_of("SELECT 1;\nSELECT 2;\n")
        assert len(c) == 64, "记录完整 sha256（MUST-13）"
        assert c == R.checksum_of("SELECT 1;\r\nSELECT 2;\r\n")


class TestSplitStatements:
    def test_single_and_multi(self):
        assert len(R.split_statements("CREATE TABLE a(x);")) == 1
        assert len(R.split_statements("CREATE TABLE a(x);\nCREATE TABLE b(y);")) == 2

    def test_multiline_statement_is_one(self):
        sql = "CREATE TABLE a (\n  x INTEGER,\n  y TEXT\n);\n"
        assert len(R.split_statements(sql)) == 1

    def test_semicolon_inside_string_literal_is_not_a_split(self):
        sql = "INSERT INTO a(x) VALUES ('a;b');\n"
        assert len(R.split_statements(sql)) == 1

    def test_missing_semicolon_is_loud(self):
        with pytest.raises(R.MigrationError):
            R.split_statements("CREATE TABLE a(x)")

    def test_two_statements_on_one_line_becomes_one_chunk(self):
        """已知限制：一行两条语句会被当成一个块 —— 执行时报清楚的错，不静默只跑一半。"""
        assert len(R.split_statements("CREATE TABLE a(x); CREATE TABLE b(y);")) == 1


class TestDiscover:
    def test_empty_tree_is_not_an_error(self, tree):
        d = R.discover(tree[0])
        assert d.migrations == {} and d.issues == [] and d.notes == []

    def test_missing_tree_is_reported(self, tmp_path):
        d = R.discover(tmp_path / "nope")
        assert d.migrations == {} and d.issues and "不存在" in d.issues[0]

    def test_sql_at_root_is_reported(self, tree):
        (tree[0] / "0001_oops.sql").write_text("CREATE TABLE a(x);", encoding="utf-8")
        d = R.discover(tree[0])
        assert d.migrations == {} and any("子目录" in i for i in d.issues)

    def test_bad_filename_is_reported_not_skipped(self, tree):
        _write(tree[0], "app/unified", "1_bad.sql", "CREATE TABLE a(x);")
        d = R.discover(tree[0])
        assert d.migrations == {} and any("文件名不合约定" in i for i in d.issues)

    def test_non_sql_file_is_a_note_not_an_error(self, tree):
        """MUST-13：非迁移文件不执行、不报错，只提示。"""
        _write(tree[0], "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        (tree[0] / "app" / "unified" / "README.md").write_text("x", encoding="utf-8")
        (tree[0] / "app" / "unified" / "0001_a.sql.bak").write_text("x", encoding="utf-8")
        d = R.discover(tree[0])
        assert d.issues == []
        assert len(d.notes) == 2

    def test_symlink_is_rejected(self, tree, monkeypatch):
        """MUST-16：符号链接可能指向库外。

        Windows 上创建符号链接需要特权，所以这里注入 ``is_symlink`` 来验证分支本身
        （真造 symlink 的路径在开发机上不可复现，不假装测到了）。
        """
        _write(tree[0], "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        real = Path.is_symlink
        monkeypatch.setattr(Path, "is_symlink", lambda self: self.suffix == ".sql" or real(self))
        d = R.discover(tree[0])
        assert any("符号链接" in i for i in d.issues)
        assert d.migrations == {}

    def test_empty_file_and_dupe_version_are_reported(self, tree):
        _write(tree[0], "app/unified", "0001_a.sql", "   \n")
        _write(tree[0], "app/unified", "0002_b.sql", "CREATE TABLE b(x);")
        _write(tree[0], "app/unified", "0002_c.sql", "CREATE TABLE c(x);")
        d = R.discover(tree[0])
        assert any("空文件" in i for i in d.issues)
        assert any("版本号重复" in i for i in d.issues)
        assert [m.path.name for m in d.migrations["app/unified"]] == ["0002_b.sql", "0002_c.sql"]

    def test_two_same_named_dbs_keep_separate_keys(self, tree):
        _write(tree[0], "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        _write(tree[0], "cattle_global/unified", "0001_b.sql", "CREATE TABLE b(x);")
        d = R.discover(tree[0])
        assert d.issues == []
        assert set(d.migrations) == {"app/unified", "cattle_global/unified"}

    def test_real_tree_is_clean(self):
        """真实迁移树允许非空（G04 已开始分批捕获），但必须**零问题**：

        文件名全部合规、无重复版本、无根目录散落；且每个库键都必须映射到真实存在的库
        （捕获时库键来自 `data/` 相对路径，映射断了说明库被移走/改名而迁移树没跟上）。

        `LAZY_CREATED_DB_KEYS` 里的库是「按需建库」的例外：库文件在业务首次取连接时
        才创建，不参与本断言（否则设计上的"不建库"会被当成映射断裂）。
        """
        d = R.discover()
        assert d.issues == [], d.issues
        for db_key, items in d.migrations.items():
            if db_key in LAZY_CREATED_DB_KEYS:
                continue
            assert R.db_key_to_path(db_key).exists(), f"{db_key} 未映射到真实库"
            versions = [m.version for m in items]
            assert versions == sorted(versions), f"{db_key} 迁移未按版本排序"


class TestForbiddenStatements:
    @pytest.mark.parametrize(
        "stmt",
        [
            "BEGIN IMMEDIATE;",
            "COMMIT;",
            "ROLLBACK;",
            "SAVEPOINT s;",
            "PRAGMA journal_mode=WAL;",
            "VACUUM;",
            "ATTACH DATABASE 'other.db' AS o;",
            "DETACH DATABASE o;",
        ],
    )
    def test_denylist(self, stmt, tree):
        _write(tree[0], "app/unified", "0001_a.sql", f"{stmt}\nCREATE TABLE a(x);")
        assert any("not allowed" in i or "不得出现" in i for i in _plan(*tree).issues)

    def test_plain_ddl_is_accepted(self, tree):
        _write(tree[0], "app/unified", "0001_a.sql", "CREATE TABLE a(x INTEGER);\nCREATE INDEX i ON a(x);")
        plan = _plan(*tree)
        assert not any("不得出现" in i for i in plan.issues), plan.issues
        assert [m.version for m in plan.pending] == ["0001"]

    def test_missing_trailing_semicolon_is_loud(self, tree):
        """契约：每条语句必须以分号结尾 —— 缺了要报错，不猜作者意图。"""
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x)\n")
        _make_db(data, "app/unified")
        with pytest.raises(R.MigrationError):
            R.apply_db(_plan(root, data), apply=True)

    def test_trailing_comment_is_fine(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);\n-- 说明：这是注释\n")
        db = _make_db(data, "app/unified")
        R.apply_db(_plan(root, data), apply=True)
        assert "a" in _tables(db)


class TestDryRunWritesNothing:
    def test_no_db_means_issue_and_no_write(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        plan = _plan(root, data)
        assert not plan.ok and any("库不存在" in i for i in plan.issues)
        R.apply_db(plan, apply=True)
        assert not (data / "app/unified.db").exists(), "绝不允许自动建库"

    def test_dry_run_does_not_touch_db(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        db = _make_db(data, "app/unified")
        plan = _plan(root, data)
        assert plan.pending and plan.ok

        R.apply_db(plan, apply=False)
        assert _tables(db) == {"seed"}, "dry-run 不得建表，也不得建记账表"

    def test_apply_skipped_when_plan_has_issues(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "PRAGMA foreign_keys=ON;\nCREATE TABLE a(x);")
        db = _make_db(data, "app/unified")
        R.apply_db(_plan(root, data), apply=True)
        assert _tables(db) == {"seed"}


class TestApply:
    def test_apply_creates_tables_and_records(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        _write(root, "app/unified", "0002_b.sql", "ALTER TABLE a ADD COLUMN y;")
        db = _make_db(data, "app/unified")

        R.apply_db(_plan(root, data), apply=True, applied_by="test")
        assert {"seed", "a", R.ACCOUNTING_TABLE} <= _tables(db)

        rows = _rows(db, f"SELECT version, name, applied_by, db_path FROM {R.ACCOUNTING_TABLE} ORDER BY version")
        assert [(r[0], r[1], r[2]) for r in rows] == [("0001", "a", "test"), ("0002", "b", "test")]
        assert rows[0][3] == str(db.resolve()), "记账里要留下解析后的绝对路径（MUST-09）"
        assert [r[1] for r in _rows(db, "PRAGMA table_info(a)")] == ["x", "y"]

    def test_second_run_is_idempotent(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        db = _make_db(data, "app/unified")

        R.apply_db(_plan(root, data), apply=True)
        plan2 = _plan(root, data)
        assert plan2.pending == [], "第二次跑不应有待应用迁移"
        R.apply_db(plan2, apply=True)
        assert _tables(db) == {"seed", "a", R.ACCOUNTING_TABLE}

    def test_in_lock_recheck_skips_already_applied(self, tree):
        """MUST-11：拿锁后复检 —— 用陈旧计划（认为未应用）再执行也不应重复 DDL。"""
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        db = _make_db(data, "app/unified")

        stale_plan = _plan(root, data)
        R.apply_db(stale_plan, apply=True)
        R.apply_db(stale_plan, apply=True)  # 同一个陈旧计划再跑一次

        assert len(_rows(db, f"SELECT version FROM {R.ACCOUNTING_TABLE}")) == 1, "不得重复应用"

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
        with pytest.raises(sqlite3.OperationalError):
            R.apply_db(_plan(root, data), apply=True)

        assert _tables(db) == {"seed", R.ACCOUNTING_TABLE}, "失败的迁移必须整体回滚"
        assert _rows(db, f"SELECT COUNT(*) FROM {R.ACCOUNTING_TABLE}")[0][0] == 0, "失败不得留下记账"

    def test_multi_statement_on_one_line_is_loud(self, tree):
        """已知限制要**响亮**：一行两条语句 → 报清楚错误，而不是只执行一半。"""
        root, data = tree
        _write(root, "app/unified", "0001_bad.sql", "CREATE TABLE a(x); CREATE TABLE b(y);")
        _make_db(data, "app/unified")
        with pytest.raises(R.MigrationError):
            R.apply_db(_plan(root, data), apply=True)

    def test_modified_applied_migration_is_rejected(self, tree):
        root, data = tree
        f = _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        _make_db(data, "app/unified")
        R.apply_db(_plan(root, data), apply=True)

        f.write_text("CREATE TABLE a(x, y);", encoding="utf-8")
        plan = _plan(root, data)
        assert not plan.ok and any("不可变" in i for i in plan.issues)


class TestNormalizeDbArg:
    """MUST-09：--db 按路径寻址，拒绝 basename。"""

    def test_accepts_absolute_path_inside_data_dir(self, tree):
        _, data = tree
        db = _make_db(data, "app/unified")
        assert R.normalize_db_arg(str(db), data_dir=data) == "app/unified"

    def test_rejects_basename(self, tree):
        _, data = tree
        with pytest.raises(R.MigrationError) as exc:
            R.normalize_db_arg("unified", data_dir=data)
        assert "不接受仅有文件名" in str(exc.value)

    @pytest.mark.parametrize("arg", ["data/app/unified.txt", "unified.db"])
    def test_rejects_non_db_or_bare_filename(self, arg, tree):
        with pytest.raises(R.MigrationError):
            R.normalize_db_arg(arg, data_dir=tree[1])

    def test_rejects_outside_data_dir(self, tree, tmp_path):
        outside = tmp_path / "elsewhere.db"
        outside.write_text("", encoding="utf-8")
        with pytest.raises(R.MigrationError) as exc:
            R.normalize_db_arg(str(outside), data_dir=tree[1])
        assert "不在" in str(exc.value)

    def test_rejects_missing_db(self, tree):
        with pytest.raises(R.MigrationError) as exc:
            R.normalize_db_arg(str(tree[1] / "app" / "nope.db"), data_dir=tree[1])
        assert "不存在" in str(exc.value)


class TestVersionAuthorityGuard:
    """并存版本权威护栏（安全审计 MUST-14 增补 / §8.3）。

    实证背景：`data/app/unified.db` 里有一张遗留的 `alembic_version`（值 `fc60ce8cc6b0`），
    而全仓无 `alembic.ini`、无 `alembic/` 目录、无读取者 ⇒ 死表但表还在。
    若 G03 直接往该库写 `schema_migrations`，同一库就会出现两套版本权威。
    """

    def _make_db_with_alembic(self, data_dir: Path, db_key: str) -> Path:
        p = _make_db(data_dir, db_key)
        conn = sqlite3.connect(p)
        conn.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
        conn.execute("INSERT INTO alembic_version VALUES ('fc60ce8cc6b0')")
        conn.commit()
        conn.close()
        return p

    def test_alembic_version_blocks_plan_and_apply(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        db = self._make_db_with_alembic(data, "app/unified")

        plan = _plan(root, data)
        assert not plan.ok
        assert any("并存的版本权威" in i and "alembic_version" in i for i in plan.issues)

        # 拒绝执行：不得建记账表、不得执行迁移
        R.apply_db(plan, apply=True)
        assert _tables(db) == {"seed", "alembic_version"}, "必须拒绝且不写任何东西"

    def test_nonzero_user_version_blocks(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        db = _make_db(data, "app/unified")
        conn = sqlite3.connect(db)
        conn.execute("PRAGMA user_version=3")
        conn.close()

        plan = _plan(root, data)
        assert not plan.ok and any("user_version=3" in i for i in plan.issues)
        R.apply_db(plan, apply=True)
        assert _tables(db) == {"seed"}

    def test_clean_db_is_unaffected(self, tree):
        """护栏不能误伤：没有其它版本权威的库照常可迁。"""
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        db = _make_db(data, "app/unified")
        conn = sqlite3.connect(db)
        assert R._foreign_version_authority(conn) == []
        conn.close()
        R.apply_db(_plan(root, data), apply=True)
        assert "a" in _tables(db)

    def test_detector_runs_readonly_on_real_db(self):
        """只读探针不抛异常即可（不断言具体结果，避免测试因人工处置 alembic 而失效）。"""
        from backend.src.shared.core.paths import DATA_DIR

        db = DATA_DIR / "app" / "unified.db"
        if not db.exists():  # pragma: no cover
            pytest.skip("本机没有 data/app/unified.db")
        conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
        try:
            found = R._foreign_version_authority(conn)
        finally:
            conn.close()
        assert isinstance(found, list)


class TestNoAutoWiring:
    def test_runner_is_not_referenced_by_boot_path(self):
        """自动迁移是禁止的：启动路径不得引用 runner。"""
        assert R.check_not_auto_wired() == []


class TestCli:
    def test_status_on_empty_tree_exits_zero(self, tree, capsys):
        rc = R.main(["--status", "--migrations-root", str(tree[0]), "--data-dir", str(tree[1])])
        assert rc == 0
        assert "还没有任何迁移文件" in capsys.readouterr().out

    def test_cli_dry_run_then_apply_end_to_end(self, tree, capsys):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        db = _make_db(data, "app/unified")
        base = ["--migrations-root", str(root), "--data-dir", str(data)]

        assert R.main(base) == 0
        assert _tables(db) == {"seed"}, "不带 --apply 必须一个字节都不写"

        assert R.main(["--apply", "--db", str(db), *base]) == 0
        out = capsys.readouterr().out
        assert "a" in _tables(db)
        assert "合计" in out, "要给出计划/已应用/跳过的计数（MUST-17）"

    def test_cli_rejects_basename(self, tree, capsys):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        rc = R.main(["--db", "unified", "--migrations-root", str(root), "--data-dir", str(data)])
        assert rc == 2
        assert "不接受仅有文件名" in capsys.readouterr().out

    def test_cli_rejects_db_without_migrations_dir(self, tree, capsys):
        root, data = tree
        db = _make_db(data, "app/other")
        rc = R.main(["--db", str(db), "--migrations-root", str(root), "--data-dir", str(data)])
        assert rc == 2
        assert "没有这个库的目录" in capsys.readouterr().out

    def test_cli_apply_continues_after_one_db_fails(self, tree, capsys):
        """QA 复核 F-02：单库失败不得以 traceback 打断整批，也不得把失败吞掉。"""
        root, data = tree
        _write(root, "app/good", "0001_a.sql", "CREATE TABLE a(x);")
        _write(root, "app/bad", "0001_bad.sql", "CREATE TABLE dup(x);\nCREATE TABLE dup(x);")
        good = _make_db(data, "app/good")
        _make_db(data, "app/bad")
        base = ["--migrations-root", str(root), "--data-dir", str(data)]

        rc = R.main(["--apply", *base])
        out = capsys.readouterr().out
        assert rc == 1, "有库失败必须非 0 退出"
        assert "a" in _tables(good), "成功的库必须照常落地（不受坏库影响）"
        assert "执行失败" in out, "失败必须出现在报告里，而不是只留 traceback"
        assert "合计" in out, "失败也要打印汇总，否则看不出哪些库已经执行"


class TestBaseline:
    """基线记账（G04 试点引入）：存量库已有表，需要"记账不执行"。"""

    def test_baseline_records_without_executing(self, tree):
        """核心语义：记账写进去，但 SQL **绝不执行** —— 表不会凭空出现。"""
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        db = _make_db(data, "app/unified")  # 空库：没有 a 表

        R.baseline_db(_plan(root, data), apply=True)
        assert _tables(db) == {"seed", R.ACCOUNTING_TABLE}, "只有记账表，业务表不得被创建"
        rows = _rows(db, f"SELECT version, applied_by FROM {R.ACCOUNTING_TABLE}")
        assert rows == [("0001", "baseline")], "applied_by 必须能区分'基线标记'与'真执行'"

    def test_baseline_is_idempotent(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        db = _make_db(data, "app/unified")
        plan = _plan(root, data)
        R.baseline_db(plan, apply=True)
        plan2 = R.baseline_db(_plan(root, data), apply=True)
        assert plan2.pending == [], "基线后不应再有 pending"
        # plan2.applied 里那 1 条是"从库里读回来的记账"，不是重复写入 —— 真正的判据是表里只有 1 行
        rows = _rows(db, f"SELECT COUNT(*) FROM {R.ACCOUNTING_TABLE}")
        assert rows[0][0] == 1, "重复基线不得重复记账"

    def test_baseline_refuses_foreign_authority(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        db = _make_db(data, "app/unified")
        conn = sqlite3.connect(db)
        conn.execute("CREATE TABLE alembic_version (version_num TEXT)")
        conn.commit()
        conn.close()
        plan = _plan(root, data)
        assert not plan.ok, "plan 阶段就会被版本权威护栏拦下"
        R.baseline_db(plan, apply=True)
        assert _tables(db) == {"seed", "alembic_version"}, "被拦后不得写入任何东西"
        # 纵深防御：绕过 plan 阶段（手工构造 ok 的 plan）也必须被 baseline 内部的护栏拦下
        disc = R.discover(root)
        raw_plan = R.DbPlan(db_key="app/unified", db_path=db, migrations=disc.migrations["app/unified"])
        with pytest.raises(R.MigrationError):
            R.baseline_db(raw_plan, apply=True)

    def test_baseline_dry_run_writes_nothing(self, tree):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        db = _make_db(data, "app/unified")
        R.baseline_db(_plan(root, data), apply=False)
        assert _tables(db) == {"seed"}

    def test_cli_baseline_requires_db(self, tree, capsys):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        rc = R.main(["--baseline", "--migrations-root", str(root), "--data-dir", str(data)])
        assert rc == 2
        assert "必须配合 --db" in capsys.readouterr().out

    def test_cli_apply_and_baseline_are_mutually_exclusive(self, tree, capsys):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        _make_db(data, "app/unified")
        rc = R.main(
            [
                "--apply",
                "--baseline",
                "--db",
                str(data / "app/unified.db"),
                "--migrations-root",
                str(root),
                "--data-dir",
                str(data),
            ]
        )
        assert rc == 2
        assert "互斥" in capsys.readouterr().out

    def test_cli_baseline_end_to_end(self, tree, capsys):
        root, data = tree
        _write(root, "app/unified", "0001_a.sql", "CREATE TABLE a(x);")
        db = _make_db(data, "app/unified")
        rc = R.main(["--baseline", "--db", str(db), "--migrations-root", str(root), "--data-dir", str(data)])
        assert rc == 0
        assert _tables(db) == {"seed", R.ACCOUNTING_TABLE}, "基线不建业务表"
        rows = _rows(db, f"SELECT version, applied_by FROM {R.ACCOUNTING_TABLE}")
        assert rows == [("0001", "baseline")], "applied_by=baseline 可与真执行区分"
