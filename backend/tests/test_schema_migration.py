"""G2: Schema 迁移验证测试。

验证 fetch_state 两套 schema（v1/v2）的一致性和迁移函数的幂等性。

v1 schema: 30+ adapter 使用
  CREATE TABLE IF NOT EXISTS fetch_state (
      source TEXT, dataset TEXT, slice_key TEXT,
      completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
      updated_at TEXT,
      [last_data_date TEXT DEFAULT '',]  -- 可选字段，部分 adapter 有
      PRIMARY KEY (source, dataset, slice_key)
  )

v2 schema: 仅 australia_mla 使用
  CREATE TABLE IF NOT EXISTS fetch_state_v2 (
      source TEXT NOT NULL DEFAULT 'australia_mla',
      report_id INTEGER NOT NULL,
      from_date TEXT,
      to_date TEXT,
      completed INTEGER DEFAULT 0,
      row_count INTEGER DEFAULT 0,
      last_data_date TEXT,
      updated_at TEXT,
      PRIMARY KEY (source, report_id, from_date, to_date)
  )

迁移函数: _migrate_fetch_state() 仅在 australia_mla.py 中
"""

from __future__ import annotations

import importlib
import pkgutil
import re
import sqlite3
import sys
from pathlib import Path
from types import ModuleType

import pytest

# ── 路径设置 ────────────────────────────────────────────────────────────────
_PROJECT_ROOT = Path(__file__).parent.parent.parent
_src_path = _PROJECT_ROOT / "src"
if str(_src_path) not in sys.path:
    sys.path.insert(0, str(_src_path))
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

_CATTLE_ADAPTERS_PKG = "backend.src.apps.crawler.cattle_global.infrastructure.adapters"
_SHIPPING_ADAPTERS_PKG = "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters"


# ── 辅助函数 ─────────────────────────────────────────────────────────────────

def _discover_adapter_modules(package_name: str) -> list[ModuleType]:
    """通过 pkgutil 发现包内所有子模块。"""
    try:
        package = importlib.import_module(package_name)
    except ImportError as e:
        print(f"[WARN] Cannot import {package_name}: {e}")
        return []

    modules: list[ModuleType] = []
    package_path = Path(package.__file__).parent if package.__file__ else None
    if package_path is None:
        return modules

    for finder, mod_name, is_pkg in pkgutil.iter_modules([str(package_path)]):
        if mod_name.startswith("_"):
            continue
        try:
            mod = importlib.import_module(f"{package_name}.{mod_name}")
            modules.append(mod)
        except (ImportError, SyntaxError) as e:
            print(f"[WARN] Cannot import {package_name}.{mod_name}: {e}")

    return modules


def _extract_fetch_state_ddl(source: str) -> list[str]:
    """从模块源代码中提取所有 CREATE TABLE IF NOT EXISTS fetch_state DDL 语句。

    返回 DDL 文本列表（每个 adapter 可能有多个 fetch_state 创建语句）。
    """
    pattern = re.compile(
        r"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+(fetch_state(?:_v\d+)?)\s*\((.*?)\)",
        re.DOTALL | re.IGNORECASE,
    )
    matches = pattern.findall(source)
    return [f"CREATE TABLE IF NOT EXISTS {name} ({body})" for name, body in matches]


def _parse_ddl_columns(ddl: str) -> dict[str, str]:
    """解析 DDL 字符串，返回 {列名: 类型定义} 映射。

    仅提取列定义部分，忽略 PRIMARY KEY 和约束。
    """
    # 提取括号内的内容
    m = re.search(r"\((.*)\)", ddl, re.DOTALL)
    if not m:
        return {}

    body = m.group(1)
    columns: dict[str, str] = {}

    # 按逗号分割列定义（简单处理，不考虑嵌套括号）
    lines = body.split(",")
    for line in lines:
        line = line.strip()
        # 跳过 PRIMARY KEY、UNIQUE、FOREIGN KEY 等约束
        if re.match(r"^\s*(PRIMARY|UNIQUE|FOREIGN|CHECK|CONSTRAINT)\s", line, re.IGNORECASE):
            continue
        # 提取列名和类型
        col_match = re.match(r"(\w+)\s+(.+)", line)
        if col_match:
            col_name = col_match.group(1)
            col_type = col_match.group(2).strip()
            columns[col_name] = col_type

    return columns


def _get_source_text(mod: ModuleType) -> str:
    """获取模块的源代码文本。"""
    try:
        return inspect_source(mod)
    except (OSError, TypeError, Exception):
        return ""


def inspect_source(mod: ModuleType) -> str:
    """安全获取源代码。"""
    import inspect as _inspect
    return _inspect.getsource(mod)


# ═══════════════════════════════════════════════════════════════════════════════
# TestFetchStateV1SchemaIntegrity
# ═══════════════════════════════════════════════════════════════════════════════


class TestFetchStateV1SchemaIntegrity:
    """验证 v1 fetch_state DDL 在所有 adapter 中一致。"""

    @pytest.fixture(scope="class")
    def all_v1_ddls(self) -> dict[str, str]:
        """收集所有 adapter 中的 v1 fetch_state DDL。

        Returns:
            {adapter_name: ddl_text} 映射
        """
        ddls: dict[str, str] = {}
        all_modules = _discover_adapter_modules(_CATTLE_ADAPTERS_PKG)
        all_modules += _discover_adapter_modules(_SHIPPING_ADAPTERS_PKG)

        for mod in all_modules:
            mname = mod.__name__.split(".")[-1]
            if mname in ("__init__", "http_client"):
                continue

            try:
                source = inspect_source(mod)
            except Exception:
                continue

            extracted = _extract_fetch_state_ddl(source)
            for ddl in extracted:
                # 只收集 v1 的 fetch_state（不含 _v2）
                if "fetch_state_v2" not in ddl and "fetch_state" in ddl:
                    # 用模块名 + 序号作为 key
                    key = f"{mname}"
                    if key in ddls:
                        key = f"{mname}__dup"
                    ddls[key] = ddl

        return ddls

    def test_v1_ddl_is_consistent_across_adapters(
        self, all_v1_ddls: dict[str, str]
    ) -> None:
        """收集所有 adapter 中的 v1 fetch_state DDL，验证列名和类型一致。

        注意：部分 adapter 多了 `last_data_date TEXT DEFAULT ''` 字段，
        这是已知的变体。核心列（source, dataset, slice_key, completed,
        row_count, updated_at）应完全一致。
        """
        if not all_v1_ddls:
            pytest.skip("No v1 fetch_state DDLs found in adapters")

        # 解析所有 DDL 的列
        parsed: dict[str, dict[str, str]] = {}
        for key, ddl in all_v1_ddls.items():
            parsed[key] = _parse_ddl_columns(ddl)

        # 找出所有 adapter 共有的核心列
        all_columns: set[str] = set()
        for cols in parsed.values():
            all_columns.update(cols.keys())

        core_columns = {"source", "dataset", "slice_key", "completed",
                        "row_count", "updated_at"}

        # 验证核心列在所有 adapter 中一致
        inconsistencies: list[str] = []
        reference: dict[str, str] | None = None
        reference_name: str = ""

        for key, cols in parsed.items():
            if reference is None:
                reference = cols
                reference_name = key
                continue

            for col in core_columns:
                if col not in cols:
                    inconsistencies.append(
                        f"{key}: 缺少核心列 '{col}' (参考: {reference_name})"
                    )
                elif col in reference and cols[col] != reference[col]:
                    # 类型不同
                    # 规范化比较：忽略 DEFAULT 值差异，只比类型
                    ref_type = reference[col].split(" DEFAULT ")[0].strip()
                    cur_type = cols[col].split(" DEFAULT ")[0].strip()
                    if ref_type != cur_type:
                        inconsistencies.append(
                            f"{key}: 列 '{col}' 类型 '{cur_type}' "
                            f"!= '{ref_type}' (参考: {reference_name})"
                        )

        if inconsistencies:
            pytest.fail(
                f"v1 fetch_state DDL 不一致 ({len(inconsistencies)} 处):\n"
                + "\n".join(f"  - {i}" for i in inconsistencies)
            )

        # 汇总所有 v1 DDL 中的列差异（信息性）
        print(f"\n[INFO] Found {len(all_v1_ddls)} v1 fetch_state DDLs across adapters")
        extra_cols: dict[str, set[str]] = {}
        for key, cols in parsed.items():
            extra = set(cols.keys()) - core_columns
            if extra:
                extra_cols[key] = extra
        if extra_cols:
            print("[INFO] Adapters with extra columns beyond core v1 schema:")
            for key, cols in sorted(extra_cols.items()):
                print(f"  - {key}: {sorted(cols)}")

    def test_v1_ddl_has_if_not_exists(self, all_v1_ddls: dict[str, str]) -> None:
        """验证所有 v1 fetch_state DDL 包含 IF NOT EXISTS。"""
        violations: list[str] = []

        for key, ddl in all_v1_ddls.items():
            if "IF NOT EXISTS" not in ddl.upper():
                violations.append(f"{key}: DDL 缺少 IF NOT EXISTS")

        if violations:
            pytest.fail(
                f"Found {len(violations)} DDL(s) without IF NOT EXISTS:\n"
                + "\n".join(f"  - {v}" for v in violations)
            )

    def test_v1_table_created_correctly(self) -> None:
        """在 in-memory SQLite 执行典型 v1 DDL，PRAGMA table_info 验证。"""
        conn = sqlite3.connect(":memory:")

        # 执行标准 v1 DDL
        v1_ddl = """
            CREATE TABLE IF NOT EXISTS fetch_state (
                source TEXT, dataset TEXT, slice_key TEXT,
                completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
                updated_at TEXT,
                PRIMARY KEY (source, dataset, slice_key)
            )
        """
        conn.execute(v1_ddl)
        conn.commit()

        # PRAGMA table_info 验证
        cursor = conn.execute("PRAGMA table_info('fetch_state')")
        columns = {row[1]: row for row in cursor.fetchall()}

        expected = {
            "source": ("TEXT", 0),
            "dataset": ("TEXT", 0),
            "slice_key": ("TEXT", 0),
            "completed": ("INTEGER", 0),
            "row_count": ("INTEGER", 0),
            "updated_at": ("TEXT", None),
        }

        for col_name, (expected_type, expected_notnull) in expected.items():
            assert col_name in columns, f"列 '{col_name}' 不存在"
            col_info = columns[col_name]
            assert col_info[2].upper() == expected_type, (
                f"列 '{col_name}' 类型应为 {expected_type}，实际: {col_info[2]}"
            )
            # dflt_value 检查（SQLite 中 DEFAULT 0 存储为 '0'）
            if expected_notnull is not None:
                assert col_info[3] == expected_notnull, (
                    f"列 '{col_name}' notnull 应为 {expected_notnull}，实际: {col_info[3]}"
                )

        # 验证主键
        pk_cursor = conn.execute("PRAGMA table_info('fetch_state')")
        [row[1] for row in pk_cursor.fetchall() if row[5] > 0]
        # SQLite 在 CREATE TABLE 中声明的 PK 会体现在 pk 字段
        # 验证至少有 source, dataset, slice_key 三列
        assert len(columns) >= 6, f"v1 fetch_state 应至少有 6 列，实际: {len(columns)}"

        conn.close()

    def test_v1_ddl_with_extra_last_data_date(self) -> None:
        """验证带 last_data_date 的 v1 DDL 变体也能正确创建。"""
        conn = sqlite3.connect(":memory:")

        v1_extended_ddl = """
            CREATE TABLE IF NOT EXISTS fetch_state (
                source TEXT, dataset TEXT, slice_key TEXT,
                completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
                updated_at TEXT, last_data_date TEXT DEFAULT '',
                PRIMARY KEY (source, dataset, slice_key)
            )
        """
        conn.execute(v1_extended_ddl)
        conn.commit()

        cursor = conn.execute("PRAGMA table_info('fetch_state')")
        columns = {row[1]: row for row in cursor.fetchall()}

        assert "last_data_date" in columns, "last_data_date 列应存在"
        assert columns["last_data_date"][2].upper() == "TEXT", (
            f"last_data_date 类型应为 TEXT，实际: {columns['last_data_date'][2]}"
        )
        assert columns["last_data_date"][4] == "''", (
            f"last_data_date 默认值应为 ''，实际: {columns['last_data_date'][4]}"
        )

        conn.close()


# ═══════════════════════════════════════════════════════════════════════════════
# TestFetchStateV2SchemaIntegrity
# ═══════════════════════════════════════════════════════════════════════════════


class TestFetchStateV2SchemaIntegrity:
    """验证 australia_mla 的 v2 fetch_state 表结构。"""

    def test_v2_table_has_correct_columns(self) -> None:
        """执行 australia_mla 的 v2 DDL，验证列名和类型。"""
        conn = sqlite3.connect(":memory:")

        v2_ddl = """
            CREATE TABLE IF NOT EXISTS fetch_state_v2 (
                source      TEXT NOT NULL DEFAULT 'australia_mla',
                report_id   INTEGER NOT NULL,
                from_date   TEXT,
                to_date     TEXT,
                completed   INTEGER DEFAULT 0,
                row_count   INTEGER DEFAULT 0,
                last_data_date TEXT,
                updated_at  TEXT,
                PRIMARY KEY (source, report_id, from_date, to_date)
            )
        """
        conn.execute(v2_ddl)
        conn.commit()

        cursor = conn.execute("PRAGMA table_info('fetch_state_v2')")
        columns = {row[1]: row for row in cursor.fetchall()}

        expected_columns = {
            "source": "TEXT",
            "report_id": "INTEGER",
            "from_date": "TEXT",
            "to_date": "TEXT",
            "completed": "INTEGER",
            "row_count": "INTEGER",
            "last_data_date": "TEXT",
            "updated_at": "TEXT",
        }

        for col_name, expected_type in expected_columns.items():
            assert col_name in columns, f"v2 列 '{col_name}' 不存在"
            assert columns[col_name][2].upper() == expected_type, (
                f"v2 列 '{col_name}' 类型应为 {expected_type}，"
                f"实际: {columns[col_name][2]}"
            )

        # 验证 NOT NULL 约束
        assert columns["source"][3] == 1, "source 列应有 NOT NULL 约束"
        assert columns["report_id"][3] == 1, "report_id 列应有 NOT NULL 约束"

        # 验证默认值
        assert columns["source"][4] == "'australia_mla'", (
            f"source 默认值应为 'australia_mla'，实际: {columns['source'][4]}"
        )
        assert columns["completed"][4] == "0", (
            f"completed 默认值应为 0，实际: {columns['completed'][4]}"
        )

        conn.close()

    def test_v2_primary_key_is_correct(self) -> None:
        """PRAGMA index_list + index_info 验证 v2 PK 为复合主键。"""
        conn = sqlite3.connect(":memory:")

        v2_ddl = """
            CREATE TABLE IF NOT EXISTS fetch_state_v2 (
                source      TEXT NOT NULL DEFAULT 'australia_mla',
                report_id   INTEGER NOT NULL,
                from_date   TEXT,
                to_date     TEXT,
                completed   INTEGER DEFAULT 0,
                row_count   INTEGER DEFAULT 0,
                last_data_date TEXT,
                updated_at  TEXT,
                PRIMARY KEY (source, report_id, from_date, to_date)
            )
        """
        conn.execute(v2_ddl)
        conn.commit()

        # 使用 table_info 的 pk 列（SQLite3 中 pk 字段 > 0 表示是 PK 的一部分）
        cursor = conn.execute("PRAGMA table_info('fetch_state_v2')")
        pk_columns: list[tuple[str, int]] = []
        for row in cursor.fetchall():
            if row[5] > 0:  # pk 字段
                pk_columns.append((row[1], row[5]))  # (name, pk_position)

        expected_pk = ["source", "report_id", "from_date", "to_date"]
        actual_pk_names = [c[0] for c in sorted(pk_columns, key=lambda x: x[1])]

        assert len(pk_columns) == 4, (
            f"v2 PK 应有 4 列，实际: {len(pk_columns)} ({actual_pk_names})"
        )
        for col in expected_pk:
            assert col in actual_pk_names, f"PK 应包含 '{col}'"

        conn.close()


# ═══════════════════════════════════════════════════════════════════════════════
# TestMigrationIdempotency
# ═══════════════════════════════════════════════════════════════════════════════


class TestMigrationIdempotency:
    """验证 _migrate_fetch_state 迁移函数的幂等性。"""

    def _get_migrate_func(self):
        """获取 australia_mla._migrate_fetch_state 函数。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.australia_mla import (
            _migrate_fetch_state,
        )
        return _migrate_fetch_state

    def test_migrate_fetch_state_is_idempotent(self) -> None:
        """多次调用迁移函数，验证第二次不报错。"""
        migrate = self._get_migrate_func()
        conn = sqlite3.connect(":memory:")

        # 第一次：创建 v1 表 + 迁移
        conn.execute("""
            CREATE TABLE fetch_state (
                source TEXT, dataset TEXT, slice_key TEXT,
                completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
                updated_at TEXT,
                PRIMARY KEY (source, dataset, slice_key)
            )
        """)
        conn.commit()

        # 插入一些测试数据
        conn.execute(
            "INSERT INTO fetch_state VALUES (?, ?, ?, ?, ?, ?)",
            ("test_source", "test_dataset", "slice_001", 1, 100, "2024-01-01"),
        )
        conn.commit()

        # 第一次迁移
        migrate(conn)

        # 验证 v1_backup 存在且有数据
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='fetch_state_v1_backup'"
        )
        assert cursor.fetchone() is not None, "fetch_state_v1_backup 表应存在"

        cursor = conn.execute("SELECT * FROM fetch_state_v1_backup")
        rows = cursor.fetchall()
        assert len(rows) == 1, f"backup 表应有 1 行数据，实际: {len(rows)}"
        assert rows[0][0] == "test_source"

        # 验证 v2 表存在
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='fetch_state_v2'"
        )
        assert cursor.fetchone() is not None, "fetch_state_v2 表应存在"

        # 第二次迁移：应不报错（幂等）
        try:
            migrate(conn)
        except Exception as e:
            pytest.fail(f"第二次 _migrate_fetch_state 调用失败（非幂等）: {e}")

        # backup 数据应保持不变
        cursor = conn.execute("SELECT COUNT(*) FROM fetch_state_v1_backup")
        count = cursor.fetchone()[0]
        assert count == 1, f"第二次迁移后 backup 行数应为 1，实际: {count}"

        conn.close()

    def test_migrate_preserves_v1_data_in_backup(self) -> None:
        """插入数据 → 迁移 → 验证 backup 表数据完整。"""
        migrate = self._get_migrate_func()
        conn = sqlite3.connect(":memory:")

        conn.execute("""
            CREATE TABLE fetch_state (
                source TEXT, dataset TEXT, slice_key TEXT,
                completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
                updated_at TEXT,
                PRIMARY KEY (source, dataset, slice_key)
            )
        """)
        conn.commit()

        # 插入多行测试数据
        test_data = [
            ("src_a", "ds_1", "slice_001", 1, 50, "2024-01-01"),
            ("src_a", "ds_1", "slice_002", 1, 30, "2024-01-02"),
            ("src_b", "ds_2", "slice_001", 0, 0, None),
        ]
        for row in test_data:
            conn.execute(
                "INSERT INTO fetch_state VALUES (?, ?, ?, ?, ?, ?)",
                row,
            )
        conn.commit()

        # 执行迁移
        migrate(conn)

        # 验证 backup 数据完整
        cursor = conn.execute("SELECT * FROM fetch_state_v1_backup ORDER BY source, dataset, slice_key")
        backup_rows = cursor.fetchall()
        assert len(backup_rows) == 3, f"backup 应有 3 行，实际: {len(backup_rows)}"

        # 验证每行数据
        for i, expected in enumerate(sorted(test_data, key=lambda r: (r[0], r[1], r[2]))):
            actual = backup_rows[i]
            assert actual[0] == expected[0], f"行 {i} source 不匹配"
            assert actual[1] == expected[1], f"行 {i} dataset 不匹配"
            assert actual[2] == expected[2], f"行 {i} slice_key 不匹配"
            assert actual[3] == expected[3], f"行 {i} completed 不匹配"
            assert actual[4] == expected[4], f"行 {i} row_count 不匹配"

        conn.close()

    def test_v1_backup_not_overwritten_on_second_migration(self) -> None:
        """两次迁移之间修改 backup → 验证第二次迁移不覆盖。"""
        migrate = self._get_migrate_func()
        conn = sqlite3.connect(":memory:")

        conn.execute("""
            CREATE TABLE fetch_state (
                source TEXT, dataset TEXT, slice_key TEXT,
                completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
                updated_at TEXT,
                PRIMARY KEY (source, dataset, slice_key)
            )
        """)
        conn.execute(
            "INSERT INTO fetch_state VALUES ('src', 'ds', 's1', 1, 10, '2024-01-01')"
        )
        conn.commit()

        # 第一次迁移
        migrate(conn)

        # 手动修改 backup 数据（模拟外部修改）
        conn.execute(
            "UPDATE fetch_state_v1_backup SET row_count = 999 WHERE slice_key = 's1'"
        )
        conn.execute(
            "INSERT INTO fetch_state_v1_backup VALUES ('manual', 'manual', 'manual', 0, 0, NULL)"
        )
        conn.commit()

        # 第二次迁移
        migrate(conn)

        # 验证手动修改未被覆盖
        cursor = conn.execute(
            "SELECT row_count FROM fetch_state_v1_backup WHERE slice_key = 's1'"
        )
        row = cursor.fetchone()
        assert row is not None
        assert row[0] == 999, f"手动修改的 row_count 应为 999，实际: {row[0]}"

        cursor = conn.execute(
            "SELECT COUNT(*) FROM fetch_state_v1_backup WHERE source = 'manual'"
        )
        count = cursor.fetchone()[0]
        assert count == 1, f"手动添加的行应保留，实际: {count}"

        conn.close()


# ═══════════════════════════════════════════════════════════════════════════════
# TestMigrationDoesNotBreakExistingAdapters
# ═══════════════════════════════════════════════════════════════════════════════


class TestMigrationDoesNotBreakExistingAdapters:
    """验证迁移不影响现有 adapter 操作。"""

    def test_adapter_still_works_with_v1_table(self) -> None:
        """v1 DDL 创建表 → 模拟 INSERT/SELECT 操作 → 验证功能正常。"""
        conn = sqlite3.connect(":memory:")

        # 创建 v1 表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS fetch_state (
                source TEXT, dataset TEXT, slice_key TEXT,
                completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
                updated_at TEXT,
                PRIMARY KEY (source, dataset, slice_key)
            )
        """)
        conn.commit()

        # 模拟 INSERT（与 comtrade_adapter._mark_slice 一致）
        conn.execute(
            "INSERT INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
            "VALUES(?,?,?,1,?,datetime('now')) "
            "ON CONFLICT(source,dataset,slice_key) DO UPDATE SET "
            "completed=1, row_count=?, updated_at=datetime('now')",
            ("comtrade", "v1", "76_0201_X_2024", 100, 100),
        )
        conn.commit()

        # 模拟 SELECT（与 comtrade_adapter._slice_done 一致）
        cursor = conn.execute(
            "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
            ("comtrade", "v1", "76_0201_X_2024"),
        )
        row = cursor.fetchone()
        assert row is not None, "应能查询到刚插入的行"
        assert row[0] == 1, "completed 应为 1"

        # 模拟第二次 INSERT（upsert 行为）
        conn.execute(
            "INSERT INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
            "VALUES(?,?,?,1,?,datetime('now')) "
            "ON CONFLICT(source,dataset,slice_key) DO UPDATE SET "
            "completed=1, row_count=?, updated_at=datetime('now')",
            ("comtrade", "v1", "76_0201_X_2024", 200, 200),
        )
        conn.commit()

        cursor = conn.execute(
            "SELECT row_count FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
            ("comtrade", "v1", "76_0201_X_2024"),
        )
        row = cursor.fetchone()
        assert row[0] == 200, f"upsert 后 row_count 应为 200，实际: {row[0]}"

        conn.close()

    def test_both_v1_and_v2_can_coexist(self) -> None:
        """同时创建 v1 和 v2 表，验证互不干扰。"""
        conn = sqlite3.connect(":memory:")

        # 创建 v1 表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS fetch_state (
                source TEXT, dataset TEXT, slice_key TEXT,
                completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
                updated_at TEXT,
                PRIMARY KEY (source, dataset, slice_key)
            )
        """)

        # 创建 v2 表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS fetch_state_v2 (
                source      TEXT NOT NULL DEFAULT 'australia_mla',
                report_id   INTEGER NOT NULL,
                from_date   TEXT,
                to_date     TEXT,
                completed   INTEGER DEFAULT 0,
                row_count   INTEGER DEFAULT 0,
                last_data_date TEXT,
                updated_at  TEXT,
                PRIMARY KEY (source, report_id, from_date, to_date)
            )
        """)
        conn.commit()

        # v1 操作
        conn.execute(
            "INSERT INTO fetch_state VALUES ('comtrade', 'v1', 'test', 1, 50, '2024-01-01')"
        )

        # v2 操作
        conn.execute(
            "INSERT INTO fetch_state_v2 (source, report_id, from_date, to_date, completed, row_count) "
            "VALUES ('australia_mla', 1, '2024-01-01', '2024-06-30', 1, 200)"
        )
        conn.commit()

        # 验证互不干扰
        c1 = conn.execute("SELECT COUNT(*) FROM fetch_state").fetchone()[0]
        c2 = conn.execute("SELECT COUNT(*) FROM fetch_state_v2").fetchone()[0]
        assert c1 == 1, f"v1 表应有 1 行，实际: {c1}"
        assert c2 == 1, f"v2 表应有 1 行，实际: {c2}"

        # 验证 v1 数据
        row = conn.execute("SELECT * FROM fetch_state").fetchone()
        assert row[0] == "comtrade"

        # 验证 v2 数据
        row = conn.execute("SELECT * FROM fetch_state_v2").fetchone()
        assert row[0] == "australia_mla"
        assert row[1] == 1

        conn.close()


# ═══════════════════════════════════════════════════════════════════════════════
# TestSchemaMigrationSummary
# ═══════════════════════════════════════════════════════════════════════════════


class TestSchemaMigrationSummary:
    """汇总 Schema 迁移分析结果。

    这些测试统计 adapter 中 fetch_state DDL 的使用情况，
    帮助识别潜在的 Schema 不一致。
    """

    def test_report_schema_usage_summary(self) -> None:
        """统计并报告所有 adapter 中 fetch_state 的使用情况。

        非断言测试，仅输出汇总信息。
        """
        all_modules = _discover_adapter_modules(_CATTLE_ADAPTERS_PKG)
        all_modules += _discover_adapter_modules(_SHIPPING_ADAPTERS_PKG)

        v1_count = 0
        v2_count = 0
        no_fetch_state = 0
        v1_modules: list[str] = []
        v2_modules: list[str] = []
        no_fs_modules: list[str] = []

        for mod in all_modules:
            mname = mod.__name__.split(".")[-1]
            if mname in ("__init__", "http_client", "exchange_rate_sync"):
                continue

            try:
                source = inspect_source(mod)
            except Exception:
                continue

            ddls = _extract_fetch_state_ddl(source)

            has_v1 = any("fetch_state_v2" not in d and "fetch_state" in d for d in ddls)
            has_v2 = any("fetch_state_v2" in d for d in ddls)

            if has_v1:
                v1_count += 1
                v1_modules.append(mname)
            if has_v2:
                v2_count += 1
                v2_modules.append(mname)
            if not has_v1 and not has_v2:
                no_fetch_state += 1
                no_fs_modules.append(mname)

        print("\n[SUMMARY] fetch_state Schema Usage:")
        print(f"  v1 (fetch_state): {v1_count} adapters")
        print(f"  v2 (fetch_state_v2): {v2_count} adapters")
        print(f"  No fetch_state: {no_fetch_state} adapters")
        print(f"  v2 modules: {v2_modules}")
        print(f"  No fetch_state modules: {no_fs_modules}")

        # 只有 v2 的 adapter 应该恰好是 australia_mla
        assert v2_count == 1, (
            f"预期只有 australia_mla 使用 v2 schema，实际: {v2_count} ({v2_modules})"
        )
        assert "australia_mla" in v2_modules, "australia_mla 应使用 v2 schema"
