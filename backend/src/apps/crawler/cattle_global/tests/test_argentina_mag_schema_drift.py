"""argentina_mag.py schema-drift 修复回归测试。

覆盖 2026-08-31 修复：
1. _union_sample 合并所有行的列键（含仅出现在后续行的列，如 mag_movimientos 的 'total'）。
2. _ensure_table_dynamic 在表已存在时，对 sample 中新增列执行 ALTER ADD COLUMN，
   避免后续行 INSERT 报 "no column named ..."。
"""

from __future__ import annotations

import sqlite3

from backend.src.apps.crawler.cattle_global.infrastructure.adapters import argentina_mag as am


def _cols(conn: sqlite3.Connection, table: str) -> set[str]:
    return {r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1. _union_sample：必须合并后续行才有的列
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_union_sample_includes_later_row_keys():
    """首行无 'total'，后续行有 'total' —— 并集必须包含 total（修复前只取 rows[0] 会漏）。"""
    rows = [
        {"col": 1.0, "en_pie": 2.0, "fecha": "2026-08-31"},
        {"col": 3.0, "en_pie": 4.0, "total": 9.0, "fecha": "2026-08-31"},
    ]
    union = am._union_sample(rows)
    assert "total" in union, "并集样本必须包含仅出现在后续行的 'total' 列"
    assert set(union.keys()) == {"col", "en_pie", "total", "fecha"}


def test_union_sample_keeps_first_non_null_type():
    """类型代表取首个非 None 值，避免 REAL/TEXT 误判。"""
    rows = [{"a": None, "fecha": "x"}, {"a": 1.5, "fecha": "y"}]
    union = am._union_sample(rows)
    assert union["a"] == 1.5


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2. _ensure_table_dynamic：表已存在时补缺失列
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def test_ensure_table_dynamic_adds_missing_column_on_existing_table():
    """复刻 mag_movimientos 场景：表首建时无 total，后续样本带 total → 必须 ALTER 补列。"""
    conn = sqlite3.connect(":memory:")
    # 首建表（模拟历史事件：首行样本无 total）
    am._ensure_table_dynamic(conn, "mag_movimientos", {"col": 0.0, "en_pie": 0.0, "fecha": "x"})
    assert "total" not in _cols(conn, "mag_movimientos")

    # 后续 fetch：并集样本包含 total（修复后 caller 传入 _union_sample(rows)）
    am._ensure_table_dynamic(conn, "mag_movimientos", {"col": 0.0, "en_pie": 0.0, "total": 5.0, "fecha": "y"})
    assert "total" in _cols(conn, "mag_movimientos"), "schema 漂移必须自动补列，否则后续行 INSERT 失败"
    conn.close()


def test_ensure_table_dynamic_idempotent_on_repeat():
    """重复传入相同列不报错（幂等）。"""
    conn = sqlite3.connect(":memory:")
    am._ensure_table_dynamic(conn, "t", {"a": 1.0, "fecha": "x"})
    am._ensure_table_dynamic(conn, "t", {"a": 2.0, "fecha": "y", "b": 3.0})
    am._ensure_table_dynamic(conn, "t", {"a": 2.0, "fecha": "y", "b": 3.0})
    assert _cols(conn, "t") == {"a", "fecha", "b", "row_hash"}
    conn.close()
