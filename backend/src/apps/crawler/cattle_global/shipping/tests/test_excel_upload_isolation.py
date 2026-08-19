"""Shipping /init scoped DELETE 回归测试（数据源隔离铁律 ADR-021）。

验证：/init（Excel 一键入库）不再整表清空 shipping_prices / shipping_routes，
只清除 Excel 涉及的 route_code 航线——不在 Excel 中的航线（如 scheduler 挂载的
collector 增量写入）必须存活。
"""

from __future__ import annotations

import sqlite3

from backend.src.apps.crawler.cattle_global.shipping.api.excel_upload import (
    _scoped_init_delete_sql,
)


def _create_shipping_schema(conn: sqlite3.Connection) -> None:
    """创建与生产 shipping_freight.db 对齐的表结构（routes 含 source 列）。"""
    conn.execute(
        """
        CREATE TABLE shipping_routes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            route_code TEXT NOT NULL UNIQUE,
            route_name TEXT NOT NULL,
            source TEXT NOT NULL,
            origin_region TEXT NOT NULL DEFAULT '',
            origin_countries TEXT NOT NULL DEFAULT '',
            destination TEXT NOT NULL DEFAULT '',
            unit TEXT NOT NULL DEFAULT '',
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE shipping_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            route_id INTEGER NOT NULL,
            price_date TEXT NOT NULL,
            index_value REAL,
            prev_value REAL,
            change_pct REAL,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(route_id, price_date),
            FOREIGN KEY (route_id) REFERENCES shipping_routes(id) ON DELETE CASCADE
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE scfis_futures (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            trade_date TEXT NOT NULL,
            close REAL NOT NULL,
            contract_type TEXT NOT NULL DEFAULT 'active'
        )
        """
    )


def _insert_route(conn: sqlite3.Connection, route_code: str, source: str) -> int:
    cur = conn.execute(
        "INSERT INTO shipping_routes (route_code, route_name, source) VALUES (?, ?, ?)",
        (route_code, f"route {route_code}", source),
    )
    return int(cur.lastrowid)


def _insert_price(conn: sqlite3.Connection, route_id: int, price_date: str, value: float) -> None:
    conn.execute(
        "INSERT INTO shipping_prices (route_id, price_date, index_value) VALUES (?, ?, ?)",
        (route_id, price_date, value),
    )


def test_scoped_init_delete_preserves_collector_routes():
    """collector 先写入的航线（不在 Excel 中）在 /init 后必须存活。"""
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys=ON")
    _create_shipping_schema(conn)

    # Excel 涉及的航线（CICFI 系列）——将被 scoped 删除
    excel_route = _insert_route(conn, "CICFI_SAM", "CICFI")
    # collector 新增的航线（不在 Excel 中，如 WCI）——必须存活
    collector_route = _insert_route(conn, "WCI_COMPOSITE", "WCI")
    _insert_price(conn, excel_route, "2026-08-18", 100.0)
    _insert_price(conn, collector_route, "2026-08-18", 200.0)
    conn.execute("INSERT INTO scfis_futures (trade_date, close) VALUES ('2026-08-18', 3000.0)")
    conn.commit()

    # /init：normal_codes = Excel 中的 route_code 集合
    stmts = _scoped_init_delete_sql({"CICFI_SAM"})
    for sql, params in stmts:
        conn.execute(sql, params)
    conn.commit()

    # Excel 航线及其价格被清除
    assert conn.execute("SELECT COUNT(*) FROM shipping_routes WHERE route_code='CICFI_SAM'").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM shipping_prices WHERE route_id=?", (excel_route,)).fetchone()[0] == 0
    # collector 航线及其价格存活
    assert conn.execute("SELECT COUNT(*) FROM shipping_routes WHERE route_code='WCI_COMPOSITE'").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM shipping_prices WHERE route_id=?", (collector_route,)).fetchone()[0] == 1
    # scfis_futures 整删（Excel 唯一写方）
    assert conn.execute("SELECT COUNT(*) FROM scfis_futures").fetchone()[0] == 0
    conn.close()


def test_scoped_init_delete_empty_codes_only_clears_scfis():
    """normal_codes 为空时：不删任何 shipping 数据，仅整删 scfis_futures。"""
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys=ON")
    _create_shipping_schema(conn)

    route_id = _insert_route(conn, "BDI_IDX", "BDI")
    _insert_price(conn, route_id, "2026-08-18", 1500.0)
    conn.execute("INSERT INTO scfis_futures (trade_date, close) VALUES ('2026-08-18', 2500.0)")
    conn.commit()

    stmts = _scoped_init_delete_sql(set())
    for sql, params in stmts:
        conn.execute(sql, params)
    conn.commit()

    assert conn.execute("SELECT COUNT(*) FROM shipping_routes").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM shipping_prices").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM scfis_futures").fetchone()[0] == 0
    conn.close()
