"""
Break-Even Repository Layer
==========================
Break-Even 业务域的数据访问层（Repository），封装所有数据库 CRUD 操作。

层级：Repository 层
依赖：sqlite3, backend.src.shared.common.db_path
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from backend.src.shared.common.db_path import get_db_path
from backend.src.shared.core.helpers import utc_now_iso

DB_PATH = get_db_path("unified.db")

# ── 连接工具 ────────────────────────────────────────────────────────────────


def _db_conn() -> sqlite3.Connection:
    """获取数据库连接。"""
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


# ── 规范化 / 序列化 ──────────────────────────────────────────────────────────


def row_to_scenario(row: sqlite3.Row) -> dict[str, Any]:
    """将数据库行转换为 dict。"""
    return {
        "id": row["id"],
        "name": row["name"],
        "description": row["description"],
        "user_id": row["user_id"],
        "advance_payment_days": row["advance_payment_days"],
        "final_payment_days": row["final_payment_days"],
        "tax_days": row["tax_days"],
        "storage_days": row["storage_days"],
        "customs_storage_profit": row["customs_storage_profit"],
        "dividend_ratio": row["dividend_ratio"],
        "joint_venture_rate": row["joint_venture_rate"],
        "entrusted_rate": row["entrusted_rate"],
        "joint_margin_ratio": row["joint_margin_ratio"],
        "entrusted_margin_ratio": row["entrusted_margin_ratio"],
        "supplier_advance_ratio": row["supplier_advance_ratio"],
        "tax_rate": row["tax_rate"],
        "unit_price": row["unit_price"],
        "quantity": row["quantity"],
        "storage_unit_cost": row["storage_unit_cost"],
        "customs_fee": row["customs_fee"],
        "other_fees": row["other_fees"],
        "daily_interest_rate": row["daily_interest_rate"],
        "calculated_results": json.loads(row["calculated_results"]) if row["calculated_results"] else None,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


# ── Repository 类 ────────────────────────────────────────────────────────────


class BreakEvenRepository:
    """Break-Even 数据访问层。"""

    def init_db(self) -> None:
        """初始化数据库表。"""
        conn = _db_conn()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS break_even_scenarios (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT,
                    user_id TEXT NOT NULL,
                    advance_payment_days INTEGER DEFAULT 270,
                    final_payment_days INTEGER DEFAULT 180,
                    tax_days INTEGER DEFAULT 160,
                    storage_days INTEGER DEFAULT 180,
                    customs_storage_profit REAL DEFAULT 0,
                    dividend_ratio REAL DEFAULT 0.3,
                    joint_venture_rate REAL DEFAULT 0.045,
                    entrusted_rate REAL DEFAULT 0.035,
                    joint_margin_ratio REAL DEFAULT 0.1,
                    entrusted_margin_ratio REAL DEFAULT 0.2,
                    supplier_advance_ratio REAL DEFAULT 0.6,
                    tax_rate REAL DEFAULT 0.2208,
                    unit_price REAL DEFAULT 50000,
                    quantity REAL DEFAULT 28,
                    storage_unit_cost REAL DEFAULT 2.1,
                    customs_fee REAL DEFAULT 5500,
                    other_fees REAL DEFAULT 0,
                    daily_interest_rate REAL DEFAULT 0.000164,
                    calculated_results TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_break_even_scenarios_user_id ON break_even_scenarios(user_id)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_break_even_scenarios_created_at ON break_even_scenarios(created_at)"
            )
            conn.commit()
        finally:
            conn.close()

    def list_scenarios(self, user_id: str) -> list[dict[str, Any]]:
        """获取用户所有方案。"""
        conn = _db_conn()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM break_even_scenarios WHERE user_id = ? ORDER BY created_at DESC",
                (user_id,),
            )
            return [row_to_scenario(row) for row in cursor.fetchall()]
        finally:
            conn.close()

    def get_scenario(self, scenario_id: str, user_id: str) -> dict[str, Any] | None:
        """获取单个方案。"""
        conn = _db_conn()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM break_even_scenarios WHERE id = ? AND user_id = ?",
                (scenario_id, user_id),
            )
            row = cursor.fetchone()
            return row_to_scenario(row) if row else None
        finally:
            conn.close()

    def create_scenario(self, user_id: str, data: dict, calculated_results: dict) -> dict[str, Any]:
        """创建新方案。"""
        import uuid

        scenario_id = str(uuid.uuid4())
        now = utc_now_iso()

        conn = _db_conn()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO break_even_scenarios (
                    id, name, description, user_id,
                    advance_payment_days, final_payment_days, tax_days, storage_days,
                    customs_storage_profit, dividend_ratio, joint_venture_rate, entrusted_rate,
                    joint_margin_ratio, entrusted_margin_ratio, supplier_advance_ratio, tax_rate,
                    unit_price, quantity, storage_unit_cost, customs_fee, other_fees, daily_interest_rate,
                    calculated_results, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    scenario_id,
                    data.get("name"),
                    data.get("description"),
                    user_id,
                    data.get("advance_payment_days", 270),
                    data.get("final_payment_days", 180),
                    data.get("tax_days", 160),
                    data.get("storage_days", 180),
                    data.get("customs_storage_profit", 0),
                    data.get("dividend_ratio", 0.3),
                    data.get("joint_venture_rate", 0.045),
                    data.get("entrusted_rate", 0.035),
                    data.get("joint_margin_ratio", 0.1),
                    data.get("entrusted_margin_ratio", 0.2),
                    data.get("supplier_advance_ratio", 0.6),
                    data.get("tax_rate", 0.2208),
                    data.get("unit_price", 50000),
                    data.get("quantity", 28),
                    data.get("storage_unit_cost", 2.1),
                    data.get("customs_fee", 5500),
                    data.get("other_fees", 0),
                    data.get("daily_interest_rate", 0.000164),
                    json.dumps(calculated_results),
                    now,
                    now,
                ),
            )
            conn.commit()
        finally:
            conn.close()

        return self.get_scenario(scenario_id, user_id)

    def update_scenario(
        self, scenario_id: str, user_id: str, data: dict, calculated_results: dict | None = None
    ) -> dict[str, Any] | None:
        """更新方案。返回更新后的 dict。"""
        # 先获取当前值
        current = self.get_scenario(scenario_id, user_id)
        if not current:
            return None

        # 合并更新
        update_fields = []
        update_values = []

        merge_fields = [
            "name",
            "description",
            "advance_payment_days",
            "final_payment_days",
            "tax_days",
            "storage_days",
            "customs_storage_profit",
            "dividend_ratio",
            "joint_venture_rate",
            "entrusted_rate",
            "joint_margin_ratio",
            "entrusted_margin_ratio",
            "supplier_advance_ratio",
            "tax_rate",
            "unit_price",
            "quantity",
            "storage_unit_cost",
            "customs_fee",
            "other_fees",
            "daily_interest_rate",
        ]

        for field in merge_fields:
            if field in data and data[field] is not None:
                update_fields.append(f"{field} = ?")
                update_values.append(data[field])

        if calculated_results is not None:
            update_fields.append("calculated_results = ?")
            update_values.append(json.dumps(calculated_results))

        update_fields.append("updated_at = ?")
        update_values.append(utc_now_iso())
        update_values.append(scenario_id)
        update_values.append(user_id)

        conn = _db_conn()
        try:
            cursor = conn.cursor()
            cursor.execute(
                f"UPDATE break_even_scenarios SET {', '.join(update_fields)} WHERE id = ? AND user_id = ?",
                tuple(update_values),
            )
            conn.commit()
        finally:
            conn.close()

        return self.get_scenario(scenario_id, user_id)

    def delete_scenario(self, scenario_id: str, user_id: str) -> bool:
        """删除方案。返回是否成功。"""
        conn = _db_conn()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM break_even_scenarios WHERE id = ? AND user_id = ?",
                (scenario_id, user_id),
            )
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()
