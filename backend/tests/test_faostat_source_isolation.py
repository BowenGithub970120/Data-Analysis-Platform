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
