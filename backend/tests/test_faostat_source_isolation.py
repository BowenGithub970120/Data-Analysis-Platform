"""FAOSTAT 数据源隔离（单一数据源隔离铁律）测试。

验证：
1. `_ensure_source_schema` 能把旧 schema（无 source 列）的 slaughter 表迁移为
   含 source 列 + 含 source 的复合 UNIQUE，且不丢旧行。
2. FAOSTAT 的「按 source 作用域 DELETE」不会清除同一张表中其他数据源写入的行。
3. `sync_faostat_cattle` 端到端写入的行都带 source='FAOSTAT'，且保留他源行。
"""

import sqlite3

from backend.src.apps.crawler.cattle_global.infrastructure.adapters import faostat_adapter
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.faostat_adapter import (
    _ensure_source_schema,
    _inventory_ddl,
    _load_slaughter_ddl,
    sync_faostat_cattle,
)  # noqa: I001


# 旧 schema：不带 source 列 / 复合 UNIQUE 不含 source
def _old_mexico_ddl() -> str:
    return """
    CREATE TABLE IF NOT EXISTS mexico_slaughter (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL,
        state TEXT NOT NULL DEFAULT '',
        species TEXT NOT NULL DEFAULT 'Cattle',
        category TEXT NOT NULL DEFAULT '',
        head_count INTEGER DEFAULT 0,
        carcass_weight_kg REAL,
        unit TEXT NOT NULL DEFAULT 'HEAD',
        inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(date, state, species, category)
    )
    """


def _source_cols(conn, table):
    return [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]


def _unique_includes_source(conn, table):
    # 注意：SQLite 无名 UNIQUE 约束会生成 `sqlite_autoindex_<表>_N` 自动索引，
    # 也必须纳入检查——source 是否属于某 UNIQUE 的关键在于它是否出现在任一索引列中。
    idxs = conn.execute(f"PRAGMA index_list({table})").fetchall()
    for row in idxs:
        idx_name = row[1]
        cols = conn.execute(f"PRAGMA index_info({idx_name})").fetchall()
        col_names = [c[2] for c in cols]
        if "source" in col_names:
            return True
    return False


def test_ensure_source_schema_migrates_old_table(tmp_path):
    db = str(tmp_path / "t.db")
    conn = sqlite3.connect(db)
    conn.execute(_old_mexico_ddl())
    # 旧行（无 source 概念）
    conn.execute(
        "INSERT INTO mexico_slaughter (date, state, species, category, unit, head_count, carcass_weight_kg) "
        "VALUES ('2018-01-01','National','Cattle','All','HEAD',10,20)"
    )
    conn.commit()

    ddl = _load_slaughter_ddl("mexico")
    _ensure_source_schema(conn, "mexico_slaughter", ddl)

    # source 列已存在
    assert "source" in _source_cols(conn, "mexico_slaughter")
    # 复合 UNIQUE 含 source
    assert _unique_includes_source(conn, "mexico_slaughter")
    # 旧行保留，且被归因 FAOSTAT
    rows = conn.execute("SELECT date, source FROM mexico_slaughter WHERE date='2018-01-01'").fetchall()
    assert len(rows) == 1
    assert rows[0][1] == "FAOSTAT"

    # 幂等：再次调用不报错、不重复行
    _ensure_source_schema(conn, "mexico_slaughter", ddl)
    assert conn.execute("SELECT COUNT(*) FROM mexico_slaughter").fetchone()[0] == 1
    conn.close()


def test_scoped_delete_preserves_other_source(tmp_path):
    db = str(tmp_path / "t.db")
    conn = sqlite3.connect(db)
    # 用新 DDL 建表（带 source）
    ddl = _load_slaughter_ddl("mexico")
    conn.execute(ddl)
    # FAOSTAT 行
    conn.execute(
        "INSERT INTO mexico_slaughter (date, state, species, category, unit, head_count, "
        "carcass_weight_kg, source) VALUES ('2020-01-01','National','Cattle','All','HEAD',1,1,'FAOSTAT')"
    )
    # 他源行（如未来 SENASICA 接入）
    conn.execute(
        "INSERT INTO mexico_slaughter (date, state, species, category, unit, head_count, "
        "carcass_weight_kg, source) VALUES ('2019-01-01','National','Cattle','All','HEAD',999,999,'SENASICA')"
    )
    conn.commit()

    # 仅清除 FAOSTAT 行
    conn.execute("DELETE FROM mexico_slaughter WHERE source = 'FAOSTAT'")
    remaining = conn.execute("SELECT source FROM mexico_slaughter").fetchall()
    assert [r[0] for r in remaining] == ["SENASICA"]
    conn.close()


def test_sync_faostat_writes_source_and_preserves_other_source(tmp_path, monkeypatch):
    db = str(tmp_path / "t.db")
    conn = sqlite3.connect(db)
    # 旧 schema 建表，触发迁移路径
    conn.execute(_old_mexico_ddl())
    conn.commit()

    fake = {
        "mexico": {
            "slaughter": [(2020, 100)],
            "production": [(2020, 5)],
            "stocks": [(2020, 50)],
        }
    }

    def _fake_parse(zip_path):
        return fake

    monkeypatch.setattr(faostat_adapter, "parse_qcl_cattle", _fake_parse)

    # 第一次同步（会迁移 schema + 写入 FAOSTAT 行）
    sync_faostat_cattle(conn, db, "mexico", "dummy.zip", slaughter_ddl=_load_slaughter_ddl("mexico"))

    # 插入他源行，模拟其他国家源接入后写入
    conn.execute(
        "INSERT INTO mexico_slaughter (date, state, species, category, unit, head_count, "
        "carcass_weight_kg, source) VALUES ('2019-01-01','National','Cattle','All','HEAD',999,999,'SENASICA')"
    )
    conn.commit()

    # 第二次同步（重跑）：scoped DELETE 只清 FAOSTAT，不应触碰 SENASICA
    sync_faostat_cattle(conn, db, "mexico", "dummy.zip", slaughter_ddl=_load_slaughter_ddl("mexico"))

    total = conn.execute("SELECT COUNT(*) FROM mexico_slaughter").fetchone()[0]
    faostat_n = conn.execute("SELECT COUNT(*) FROM mexico_slaughter WHERE source='FAOSTAT'").fetchone()[0]
    senasica_n = conn.execute("SELECT COUNT(*) FROM mexico_slaughter WHERE source='SENASICA'").fetchone()[0]
    assert faostat_n == 1
    assert senasica_n == 1
    assert total == 2

    # inventory 表同样带 source='FAOSTAT'
    inv_n = conn.execute("SELECT COUNT(*) FROM mexico_inventory WHERE source='FAOSTAT'").fetchone()[0]
    assert inv_n == 1
    assert "source" in _source_cols(conn, "mexico_inventory")
    conn.close()


def test_inventory_ddl_has_source_and_composite_unique():
    conn = sqlite3.connect(":memory:")
    conn.execute(_inventory_ddl("mexico_inventory"))
    assert "source" in _source_cols(conn, "mexico_inventory")
    assert _unique_includes_source(conn, "mexico_inventory")
    conn.close()


def test_ensure_source_schema_failfast_without_ddl(tmp_path):
    """兜底分支（ddl=None）必须 fail-fast，禁止静默降级为「仅补列无 UNIQUE」。

    对应修复 2：原实现在无 DDL 时只 ALTER ADD COLUMN source 而不重建复合 UNIQUE，
    会让隔离铁律形同虚设。现改为抛 RuntimeError 强制调用方传入正确 DDL。
    """
    import pytest

    db = str(tmp_path / "t.db")
    conn = sqlite3.connect(db)
    # 旧 schema（缺 source 列）
    conn.execute(_old_mexico_ddl())
    conn.commit()

    with pytest.raises(RuntimeError):
        _ensure_source_schema(conn, "mexico_slaughter", None)

    # 防御性断言：fail-fast 未偷偷补列（表仍无 source 列）
    assert "source" not in _source_cols(conn, "mexico_slaughter")
    conn.close()


def test_clean_source_table_scoped_delete_preserves_other_source(tmp_path, monkeypatch):
    """修复 1 验证：多源表清洗只清本源行，绝不触碰其他数据源写入的行。

    回归风险：修复前 _clean_source_table 是整表 `DELETE FROM t` 后重插，
    一旦为多源表加清洗规则会清空其他源（如 SENASICA）写入的行。
    修复后多源表改用 `DELETE FROM t WHERE source=?`（携带 self.source_name）。
    """
    import backend.src.apps.crawler.cattle_global.infrastructure.shared.data_cleaner as dc_mod
    from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

    rule = ("TEST", "test_multi", lambda rows: [])  # 清洗规则：过滤掉所有 TEST 行
    monkeypatch.setattr(dc_mod, "CLEANING_RULES", [rule])

    inst = BaseCollector(db_session=None)
    inst.source_name = "TEST"

    db = str(tmp_path / "t.db")
    conn = sqlite3.connect(db)
    conn.execute(
        """
        CREATE TABLE test_multi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            val REAL,
            source TEXT NOT NULL DEFAULT 'TEST',
            UNIQUE(date, source)
        )
        """
    )
    conn.execute("INSERT INTO test_multi (date, val, source) VALUES ('2020-01-01', 1, 'TEST')")
    conn.execute("INSERT INTO test_multi (date, val, source) VALUES ('2019-01-01', 9, 'OTHER')")
    conn.commit()

    conn.execute("BEGIN")
    n = inst._clean_source_table(conn, "test_multi")
    conn.commit()

    # TEST 源行被 scoped 清空，OTHER 源行必须保留（修复前会被整表 DELETE 误删）
    remaining = conn.execute("SELECT source FROM test_multi").fetchall()
    assert [r[0] for r in remaining] == ["OTHER"]
    assert n == 1
    conn.close()


def test_clean_source_table_legacy_table_no_source_col_full_delete(tmp_path, monkeypatch):
    """遗留单源表（无 source 列）仍走整表 DELETE 清洗语义，不被修复破坏。"""
    import backend.src.apps.crawler.cattle_global.infrastructure.shared.data_cleaner as dc_mod
    from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

    rule = ("TEST", "test_legacy", lambda rows: [])
    monkeypatch.setattr(dc_mod, "CLEANING_RULES", [rule])

    inst = BaseCollector(db_session=None)
    inst.source_name = "TEST"

    db = str(tmp_path / "t.db")
    conn = sqlite3.connect(db)
    conn.execute(
        """
        CREATE TABLE test_legacy (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            val REAL
        )
        """
    )
    conn.execute("INSERT INTO test_legacy (date, val) VALUES ('2020-01-01', 1)")
    conn.commit()

    conn.execute("BEGIN")
    n = inst._clean_source_table(conn, "test_legacy")
    conn.commit()

    # 无 source 列的遗留表：保持原整表 DELETE 语义，行被清空且不报错
    assert conn.execute("SELECT COUNT(*) FROM test_legacy").fetchone()[0] == 0
    assert n == 1
    conn.close()


def test_ensure_source_schema_migrates_source_col_but_missing_source_unique(tmp_path):
    """历史遗留「ALTER 仅补 source 列、UNIQUE 仍是 (date)」的表必须被迁移重建。

    回归风险：幂等判断若只看「有无 source 列」会直接 return，
    导致表有 source 列却缺含 source 的复合 UNIQUE——跨源写入同一 date 会被静默覆盖。
    修复后幂等条件 = source 列存在 **且** 复合 UNIQUE 含 source。
    """
    db = str(tmp_path / "t.db")
    conn = sqlite3.connect(db)
    # 模拟历史遗留形态：有 source 列，但 UNIQUE 只含 date（ALTER 补列产物）
    conn.execute(
        """
        CREATE TABLE mexico_inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            head_count INTEGER DEFAULT 0,
            source TEXT NOT NULL DEFAULT 'FAOSTAT',
            inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE(date)
        )
        """
    )
    conn.execute("INSERT INTO mexico_inventory (date, head_count, source) VALUES ('2020-01-01', 100, 'FAOSTAT')")
    conn.commit()

    assert "source" in _source_cols(conn, "mexico_inventory")
    assert not _unique_includes_source(conn, "mexico_inventory")  # 迁移前：UNIQUE 缺 source

    _ensure_source_schema(conn, "mexico_inventory", _inventory_ddl("mexico_inventory"))

    # 迁移后：复合 UNIQUE 含 source（(date, source)）
    assert _unique_includes_source(conn, "mexico_inventory")
    # 旧行保留且归因 FAOSTAT
    rows = conn.execute("SELECT date, source FROM mexico_inventory").fetchall()
    assert len(rows) == 1
    assert rows[0][1] == "FAOSTAT"
    # 幂等：再次调用直接返回，不重复迁移
    _ensure_source_schema(conn, "mexico_inventory", _inventory_ddl("mexico_inventory"))
    assert conn.execute("SELECT COUNT(*) FROM mexico_inventory").fetchone()[0] == 1
    conn.close()


def test_sync_faostat_migrates_inventory_table_too(tmp_path, monkeypatch):
    """sync_faostat_cattle 必须对 inventory 表同样执行 schema 迁移。

    回归风险：此前仅迁移 slaughter 表，inventory 表若以历史形态存在
    （有 source 列但 UNIQUE 只有 date），sync 后仍缺含 source 的复合 UNIQUE。
    """
    db = str(tmp_path / "t.db")
    conn = sqlite3.connect(db)
    conn.execute(_old_mexico_ddl())
    # 历史形态 inventory：有 source 列但 UNIQUE 只有 date
    conn.execute(
        """
        CREATE TABLE mexico_inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            head_count INTEGER DEFAULT 0,
            source TEXT NOT NULL DEFAULT 'FAOSTAT',
            inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE(date)
        )
        """
    )
    conn.commit()

    fake = {
        "mexico": {
            "slaughter": [(2020, 100)],
            "production": [(2020, 5)],
            "stocks": [(2020, 50)],
        }
    }

    def _fake_parse(zip_path):
        return fake

    monkeypatch.setattr(faostat_adapter, "parse_qcl_cattle", _fake_parse)

    sync_faostat_cattle(conn, db, "mexico", "dummy.zip", slaughter_ddl=_load_slaughter_ddl("mexico"))

    # inventory 表已迁移：UNIQUE 含 source，且存量行归因 FAOSTAT
    assert _unique_includes_source(conn, "mexico_inventory")
    inv_n = conn.execute("SELECT COUNT(*) FROM mexico_inventory WHERE source='FAOSTAT'").fetchone()[0]
    assert inv_n >= 1
    conn.close()
