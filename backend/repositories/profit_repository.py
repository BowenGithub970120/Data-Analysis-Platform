"""
Profit Repository Layer
=====================
Profit 业务域的数据访问层。

层级：Repository 层
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from backend.core.helpers import utc_now_iso
from backend.utils.db_path import get_db_path

DB_PATH = get_db_path("profit_analysis.db")


def _db_conn() -> sqlite3.Connection:
    """获取数据库连接。"""
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


def _row_to_record(row: sqlite3.Row) -> dict[str, Any]:
    """将数据库行转换为业务记录 dict。"""
    return {
        "id": row["id"],
        "userId": row["user_id"],
        "userEmail": row["user_email"],
        "userName": row["user_name"] or "未知用户",
        "createTime": row["create_time"],
        "updateTime": row["update_time"],
        "businessData": json.loads(row["business_data"] or "{}"),
    }


def _row_to_draft(row: sqlite3.Row) -> dict[str, Any]:
    """将数据库行转换为草稿 dict。"""
    return {
        "id": row["id"],
        "userId": row["user_id"],
        "userEmail": row["user_email"],
        "formData": json.loads(row["draft_data"] or "{}"),
        "draftData": json.loads(row["draft_data"] or "{}"),
        "currentStep": row["current_step"] or 0,
        "createTime": row["create_time"],
        "updateTime": row["update_time"],
    }


class ProfitRepository:
    """Profit 数据访问层。"""

    def init_db(self) -> None:
        """初始化数据库表。"""
        conn = _db_conn()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS profit_business (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id       TEXT NOT NULL DEFAULT '',
                    user_email    TEXT NOT NULL DEFAULT '',
                    user_name     TEXT,
                    business_data TEXT NOT NULL DEFAULT '{}',
                    create_time   TEXT NOT NULL,
                    update_time   TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS profit_drafts (
                    id           INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id      TEXT NOT NULL UNIQUE,
                    user_email   TEXT,
                    draft_data   TEXT NOT NULL DEFAULT '{}',
                    current_step INTEGER DEFAULT 0,
                    create_time  TEXT NOT NULL,
                    update_time  TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_profit_business_user_id ON profit_business(user_id);
                CREATE INDEX IF NOT EXISTS idx_profit_business_create ON profit_business(create_time DESC);
                CREATE INDEX IF NOT EXISTS idx_profit_drafts_user_id ON profit_drafts(user_id);
            """
            )
            conn.commit()
        finally:
            conn.close()

    # ── 业务记录 CRUD ──────────────────────────────────────────────────────

    def list_records(
        self,
        user_id: str,
        is_admin: bool,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        """获取业务记录列表。返回 (records, total)。"""
        conn = _db_conn()
        try:
            where, params = [], []
            if keyword:
                where.append("business_data LIKE ?")
                params.append(f"%{keyword}%")
            if user_id and not is_admin:
                where.append("user_id = ?")
                params.append(user_id)
            w = ("WHERE " + " AND ".join(where)) if where else ""
            offset = (page - 1) * page_size
            total = conn.execute("SELECT COUNT(*) FROM profit_business " + w, params).fetchone()[0]
            rows = conn.execute(
                "SELECT * FROM profit_business " + w + " ORDER BY create_time DESC LIMIT ? OFFSET ?",
                params + [page_size, offset],
            ).fetchall()
            return [_row_to_record(r) for r in rows], total
        finally:
            conn.close()

    def get_record(self, record_id: int) -> dict | None:
        """获取单个业务记录。"""
        conn = _db_conn()
        try:
            row = conn.execute("SELECT * FROM profit_business WHERE id=?", [record_id]).fetchone()
            return _row_to_record(row) if row else None
        finally:
            conn.close()

    def create_record(self, user_id: str, email: str, name: str, business_data: dict) -> int:
        """创建业务记录。返回新记录 ID。"""
        now = utc_now_iso()
        conn = _db_conn()
        try:
            cur = conn.execute(
                """INSERT INTO profit_business
                (user_id,user_email,user_name,business_data,create_time,update_time)
                VALUES (?,?,?,?,?,?)""",
                [user_id, email, name, json.dumps(business_data, ensure_ascii=False), now, now],
            )
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()

    def update_record(self, record_id: int, business_data: dict) -> bool:
        """更新业务记录。返回是否成功。"""
        now = utc_now_iso()
        conn = _db_conn()
        try:
            conn.execute(
                "UPDATE profit_business SET business_data=?,update_time=? WHERE id=?",
                [json.dumps(business_data, ensure_ascii=False), now, record_id],
            )
            conn.commit()
            return True
        finally:
            conn.close()

    def delete_record(self, record_id: int) -> bool:
        """删除业务记录。返回是否成功。"""
        conn = _db_conn()
        try:
            conn.execute("DELETE FROM profit_business WHERE id=?", [record_id])
            conn.commit()
            return True
        finally:
            conn.close()

    def delete_all_records(self) -> int:
        """清空全部业务记录。返回删除数量。"""
        conn = _db_conn()
        try:
            cur = conn.execute("DELETE FROM profit_business")
            conn.commit()
            return cur.rowcount
        finally:
            conn.close()

    # ── 草稿 CRUD ──────────────────────────────────────────────────────────

    def get_draft(self, user_id: str) -> dict | None:
        """获取用户草稿。"""
        conn = _db_conn()
        try:
            row = conn.execute(
                """SELECT id,user_id,user_email,draft_data,current_step,create_time,update_time
                FROM profit_drafts WHERE user_id=?""",
                [user_id],
            ).fetchone()
            return _row_to_draft(row) if row else None
        finally:
            conn.close()

    def save_draft(self, user_id: str, email: str, draft_data: dict, current_step: int) -> None:
        """保存草稿（upsert）。"""
        now = utc_now_iso()
        conn = _db_conn()
        try:
            draft_json = json.dumps(draft_data, ensure_ascii=False)
            existing = conn.execute("SELECT id FROM profit_drafts WHERE user_id=?", [user_id]).fetchone()
            if existing:
                conn.execute(
                    """UPDATE profit_drafts
                    SET draft_data=?,current_step=?,update_time=?
                    WHERE user_id=?""",
                    [draft_json, current_step, now, user_id],
                )
            else:
                conn.execute(
                    """INSERT INTO profit_drafts
                    (user_id,user_email,draft_data,current_step,create_time,update_time)
                    VALUES (?,?,?,?,?,?)""",
                    [user_id, email, draft_json, current_step, now, now],
                )
            conn.commit()
        finally:
            conn.close()

    def delete_draft(self, user_id: str) -> None:
        """删除草稿。"""
        conn = _db_conn()
        try:
            conn.execute("DELETE FROM profit_drafts WHERE user_id=?", [user_id])
            conn.commit()
        finally:
            conn.close()
