"""基础数据 Service — 从 routers/system/base_data_service.py 提取的业务逻辑层。

负责：
- 通用基础数据的 CRUD 操作
- 统计查询
- 国家/银行/客户等静态查询

Router 层只保留：参数校验 → 调用 service → 返回结果
"""

from __future__ import annotations

import logging
import os
import sqlite3
from typing import Any

from fastapi import HTTPException

from backend.utils.db_path import get_db_path

logger = logging.getLogger(__name__)

BASE_DATA_DB_PATH = get_db_path("base_data.db")

GENERIC_TABLE_CONFIG: dict[str, dict[str, Any]] = {
    "payment-banks": {"table": "payment_banks", "order_by": "bank_name"},
    "banks": {"table": "payment_banks", "order_by": "bank_name"},
    "customers": {"table": "customers", "order_by": "customer_name"},
    "products": {"table": "products", "order_by": "product_name"},
    "countries": {"table": "countries", "order_by": "country_name"},
    "categories": {"table": "categories", "order_by": "category_name"},
    "tax-rates": {"table": "tax_rates", "order_by": "effective_date"},
    "tax_rates": {"table": "tax_rates", "order_by": "effective_date"},
    "suppliers": {"table": "suppliers", "order_by": "supplier_name"},
    "warehouses": {"table": "warehouses", "order_by": "warehouse_name"},
    "transport_types": {"table": "transport_types", "order_by": "transport_type"},
    "execution_statuses": {"table": "execution_statuses", "order_by": "status_name"},
    "document_submission_modes": {"table": "document_submission_modes", "order_by": "mode_name"},
    "currencies": {"table": "currencies", "order_by": "currency_code"},
    "receiving_banks": {"table": "receiving_banks", "order_by": "bank_name"},
    "shipping_schedule": {"table": "shipping_schedule", "order_by": "arrival_date"},
    "customs_clearance_fees": {"table": "customs_clearance_fees", "order_by": "payment_date"},
    "category_overdue_rules": {"table": "category_overdue_rules", "order_by": "category_name"},
    "financing_banks": {"table": "financing_banks", "order_by": "bank_name"},
}

# 白名单：允许在动态 SQL 中使用的表名
_VALID_TABLES = {
    "payment_banks",
    "countries",
    "categories",
    "tax_rates",
    "suppliers",
    "warehouses",
    "transport_types",
    "execution_statuses",
    "document_submission_modes",
    "currencies",
    "receiving_banks",
    "shipping_schedule",
    "customs_clearance_fees",
    "category_overdue_rules",
    "financing_banks",
    "products",
    "customers",
    "prices",
}


def get_db_connection() -> sqlite3.Connection:
    """获取数据库连接（含 WAL 模式和并发超时保护）"""
    if not os.path.exists(BASE_DATA_DB_PATH):
        raise HTTPException(status_code=500, detail=f"基础数据库不存在: {BASE_DATA_DB_PATH}")
    conn = sqlite3.connect(BASE_DATA_DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


def safe_table_name(name: str) -> str:
    """校验表名是否在允许的白名单内，防止 SQL 注入"""
    if name not in _VALID_TABLES:
        raise HTTPException(status_code=400, detail=f"非法表名引用: {name}")
    return f'"{name}"'


def table_exists(cursor: sqlite3.Cursor, table_name: str) -> bool:
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name = ? LIMIT 1", (table_name,))
    return cursor.fetchone() is not None


def get_table_columns(cursor: sqlite3.Cursor, table_name: str) -> list[str]:
    safe_name = safe_table_name(table_name)
    cursor.execute("PRAGMA table_info(" + safe_name + ")")
    return [row[1] for row in cursor.fetchall()]


# ── 通用数据操作 ──────────────────────────────────────────────────────────


def build_generic_records(table_name: str, order_by: str | None, search: str | None, limit: int, offset: int) -> dict:
    """通用基础数据列表查询"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if not table_exists(cursor, table_name):
            raise HTTPException(status_code=404, detail=f"基础数据表不存在: {table_name}")

        columns = get_table_columns(cursor, table_name)
        if not columns:
            return {"records": [], "total": 0}

        safe_table = safe_table_name(table_name)
        active_clause = "WHERE is_active = 1" if "is_active" in columns else "WHERE 1=1"
        params: list[Any] = []

        if search:
            text_columns = [c for c in columns if c not in {"id", "is_active", "created_at", "updated_at"}]
            if text_columns:
                like_clause = " OR ".join([f"CAST({col} AS TEXT) LIKE ?" for col in text_columns])
                active_clause += f" AND ({like_clause})"
                params.extend([f"%{search}%"] * len(text_columns))

        count_sql = f"SELECT COUNT(*) FROM {safe_table} {active_clause}"
        cursor.execute(count_sql, params)
        total = int(cursor.fetchone()[0] or 0)

        safe_order = order_by if order_by in columns else (columns[0] if columns else "rowid")
        query_sql = f"SELECT * FROM {safe_table} {active_clause} ORDER BY {safe_order} LIMIT ? OFFSET ?"
        query_params = [*params, limit, offset]
        cursor.execute(query_sql, query_params)
        records = [dict(row) for row in cursor.fetchall()]
        return {"records": records, "total": total}
    finally:
        conn.close()


# ── 统计 ──────────────────────────────────────────────────────────────────


def get_stats() -> dict[str, int]:
    """返回基础数据各表数量统计"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        stats: dict[str, int] = {}
        for key, config in GENERIC_TABLE_CONFIG.items():
            table_name = config["table"]
            if not table_exists(cursor, table_name):
                stats[key] = 0
                continue
            columns = get_table_columns(cursor, table_name)
            where_clause = " WHERE is_active = 1" if "is_active" in columns else ""
            safe_table = safe_table_name(table_name)
            cursor.execute("SELECT COUNT(*) FROM " + safe_table + where_clause)
            stats[key] = int(cursor.fetchone()[0] or 0)
        return stats
    finally:
        conn.close()


# ── 特定数据查询 ──────────────────────────────────────────────────────────


def get_country_by_name(country_name: str) -> dict | None:
    """根据国家名称获取国家信息（含默认付款天数）"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT country_name, default_payment_days, has_trade_agreement
            FROM countries
            WHERE country_name = ? AND is_active = 1
            LIMIT 1
            """,
            (country_name,),
        )
        row = cursor.fetchone()
    finally:
        conn.close()

    if not row:
        return None
    return {"country_name": row[0], "default_payment_days": row[1] or 0, "has_trade_agreement": row[2] or 0}


def get_bank_fee_info(bank_name: str) -> dict:
    """根据银行名称获取费率信息"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT rate, min_fee, max_fee, telegram_fee, discount_spread
            FROM payment_banks
            WHERE bank_name = ? AND is_active = 1
            """,
            (bank_name,),
        )
        row = cursor.fetchone()
    finally:
        conn.close()

    if row:
        return {
            "rate": row[0] or 0.001,
            "min_fee": row[1] or 0,
            "max_fee": row[2] or 0,
            "telegram_fee": row[3] or 0,
            "discount_spread": row[4] or 0,
        }
    else:
        logger.warning(f"[WARN] 未找到银行: {bank_name}，返回默认值")
        return {"rate": 0.001, "min_fee": 0, "max_fee": 0, "telegram_fee": 0, "discount_spread": 0}


def get_customer_penalty_rate(customer_name: str) -> dict:
    """根据客户名称获取违约费率"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT default_penalty_rate
            FROM customers
            WHERE customer_name = ? AND is_active = 1
            """,
            (customer_name,),
        )
        row = cursor.fetchone()
    finally:
        conn.close()

    if row:
        return {"default_penalty_rate": row[0] or 0}
    else:
        logger.warning(f"[WARN] 未找到客户: {customer_name}，返回默认值")
        return {"default_penalty_rate": 0}
