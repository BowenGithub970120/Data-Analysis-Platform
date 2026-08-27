"""FAOSTAT 数据源隔离（单一数据源隔离铁律）测试。

2026-08-27 政策收紧：FAOSTAT 4 国 QCL 替代表同步（sync_faostat_cattle /
_inventory_ddl / _load_slaughter_ddl / parse_qcl_cattle）已**整体删除**，
任何国家都不再从 FAOSTAT 同步替代数据。本文件相应移除 sync_faostat_cattle
相关测试，仅保留对 `_ensure_source_schema`（仍被 FAOSTAT Trade 域
sync_faostat_trade 使用）的 schema 迁移测试。

验证（保留）：
1. `_ensure_source_schema` 能把旧 schema（无 source 列）的表迁移为
   含 source 列 + 含 source 的复合 UNIQUE，且不丢旧行。
2. 按 source 作用域 DELETE 不会清除同一张表中其他数据源写入的行。
3. 无 DDL 时 fail-fast（禁止静默降级为「仅补列无 UNIQUE」）。
"""

import sqlite3

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.faostat_adapter import (
    _ensure_source_schema,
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


# 迁移目标 DDL：含 source 列 + 含 source 的复合 UNIQUE（与存量屠宰表形态一致）
def _target_mexico_ddl() -> str:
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
        source TEXT NOT NULL DEFAULT 'FAOSTAT',
        inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(date, state, species, category, source)
    )
    """


# 迁移目标 DDL（inventory 形态）：含 source 列 + UNIQUE(date, source)
def _target_inventory_ddl() -> str:
    return """
    CREATE TABLE IF NOT EXISTS mexico_inventory (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL,
        head_count INTEGER DEFAULT 0,
        source TEXT NOT NULL DEFAULT 'FAOSTAT',
        inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(date, source)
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

    _ensure_source_schema(conn, "mexico_slaughter", _target_mexico_ddl())

    # source 列已存在
    assert "source" in _source_cols(conn, "mexico_slaughter")
    # 复合 UNIQUE 含 source
    assert _unique_includes_source(conn, "mexico_slaughter")
    # 旧行保留，且被归因 FAOSTAT
    rows = conn.execute("SELECT date, source FROM mexico_slaughter WHERE date='2018-01-01'").fetchall()
    assert len(rows) == 1
    assert rows[0][1] == "FAOSTAT"

    # 幂等：再次调用不报错、不重复行
    _ensure_source_schema(conn, "mexico_slaughter", _target_mexico_ddl())
    assert conn.execute("SELECT COUNT(*) FROM mexico_slaughter").fetchone()[0] == 1
    conn.close()


def test_scoped_delete_preserves_other_source(tmp_path):
    db = str(tmp_path / "t.db")
    conn = sqlite3.connect(db)
    # 用新 DDL 建表（带 source）
    conn.execute(_target_mexico_ddl())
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

    _ensure_source_schema(conn, "mexico_inventory", _target_inventory_ddl())

    # 迁移后：复合 UNIQUE 含 source（(date, source)）
    assert _unique_includes_source(conn, "mexico_inventory")
    # 旧行保留且归因 FAOSTAT
    rows = conn.execute("SELECT date, source FROM mexico_inventory").fetchall()
    assert len(rows) == 1
    assert rows[0][1] == "FAOSTAT"
    # 幂等：再次调用直接返回，不重复迁移
    _ensure_source_schema(conn, "mexico_inventory", _target_inventory_ddl())
    assert conn.execute("SELECT COUNT(*) FROM mexico_inventory").fetchone()[0] == 1
    conn.close()
