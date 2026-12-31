"""经营分析上下文 - 仓储实现

⚠️ 数据库命名现状（2026-10-03 审计标记）：
  本模块使用 profit_analysis.db 中的 camelCase 命名表（business_records, drafts），
  而数据库中还存在一套 snake_case 命名的表（profit_records），是未启用的新版设计。

  当前在用表：business_records（列: userId, userEmail, userName, businessData, createTime, updateTime）
              drafts（列: userId, email, draftData, currentStep, updateTime）
  废弃/待迁移表：profit_records（列: user_id, user_email, user_name, business_data, created_at, updated_at）

  建议：
    - 新表统一使用 snake_case（项目 ORM 模型标准）
    - 择机将 business_records/drafts 迁移到 snake_case 版本
    - 迁移方案：数据迁移 + 仓储层切换，双写验证后再删旧表
"""

import ast
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any


def _safe_deserialize(value: str | None) -> dict:
    """安全反序列化存储的 dict 字符串。

    新数据统一用 JSON 存储（json.dumps），优先 json.loads；历史遗留数据曾用
    Python repr（str(dict)）存储，json 解析失败时回退 ast.literal_eval 兼容读取。
    """
    if not value:
        return {}
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        try:
            return ast.literal_eval(value)
        except (ValueError, SyntaxError):
            return {}


def _safe_fromisoformat(value: str | None) -> datetime | None:
    """安全解析 ISO 时间字符串，失败返回 None。"""
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except (ValueError, TypeError):
        return None


from backend.src.shared.core.config import settings

from ..domain.entities import BusinessRecord, Draft
from ..domain.repositories import (
    BusinessRecordRepository,
    DraftRepository,
)


class SQLiteBusinessRecordRepository(BusinessRecordRepository):
    """业务记录 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        self._conn = sqlite3.connect(self._DB_DIR / "profit_analysis.db", check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        # 统一 WAL + busy_timeout，缓解并发写锁（项目数据库规范）
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA busy_timeout=5000")
        # Schema is owned by migrations/app/profit_analysis (applied via
        # `python -m backend.src.db.migrations.runner --db data/app/profit_analysis.db --apply`).
        # Inline CREATE TABLE removed in C3 consolidation.

    def list_records(
        self,
        user_id: str,
        is_admin: bool,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[BusinessRecord], int]:
        """获取业务记录列表"""
        offset = (page - 1) * page_size

        if is_admin:
            where_clause = ""
            params: tuple = ()
            if keyword:
                where_clause = "WHERE businessData LIKE ?"
                params = (f"%{keyword}%",)
        else:
            where_clause = "WHERE userId = ?"
            params = (user_id,)
            if keyword:
                where_clause += " AND businessData LIKE ?"
                params = (user_id, f"%{keyword}%")

        cursor = self._conn.cursor()
        cursor.execute(f"SELECT COUNT(*) FROM business_records {where_clause}", params)
        row = cursor.fetchone()
        total = int(row[0]) if row and row[0] is not None else 0

        cursor.execute(
            f"""
            SELECT * FROM business_records
            {where_clause}
            ORDER BY updateTime DESC
            LIMIT ? OFFSET ?
            """,
            (*params, page_size, offset),
        )
        rows = cursor.fetchall()

        records = []
        for row in rows:
            records.append(
                BusinessRecord(
                    id=row["id"],
                    user_id=row["userId"],
                    user_email=row["userEmail"] or "",
                    user_name=row["userName"] or "",
                    business_data=_safe_deserialize(row["businessData"]),
                    create_time=_safe_fromisoformat(row["createTime"]),
                    update_time=_safe_fromisoformat(row["updateTime"]),
                )
            )

        return records, total

    def get_record(self, record_id: int) -> BusinessRecord | None:
        """获取单个业务记录"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM business_records WHERE id = ?", (record_id,))
        row = cursor.fetchone()

        if not row:
            return None

        return BusinessRecord(
            id=row["id"],
            user_id=row["userId"],
            user_email=row["userEmail"] or "",
            user_name=row["userName"] or "",
            business_data=_safe_deserialize(row["businessData"]),
            create_time=_safe_fromisoformat(row["createTime"]),
            update_time=_safe_fromisoformat(row["updateTime"]),
        )

    def create_record(self, record: BusinessRecord) -> int:
        """创建业务记录"""
        cursor = self._conn.cursor()
        cursor.execute(
            """
            INSERT INTO business_records (userId, userEmail, userName, businessData, createTime, updateTime)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                record.user_id,
                record.user_email,
                record.user_name,
                json.dumps(record.business_data, ensure_ascii=False),
                record.create_time.isoformat(),
                record.update_time.isoformat(),
            ),
        )
        self._conn.commit()
        return cursor.lastrowid or 0

    def update_record(self, record_id: int, data: dict[str, Any]) -> None:
        """更新业务记录"""
        cursor = self._conn.cursor()
        cursor.execute(
            "UPDATE business_records SET businessData = ?, updateTime = ? WHERE id = ?",
            (json.dumps(data, ensure_ascii=False), datetime.now().isoformat(), record_id),
        )
        self._conn.commit()

    def delete_record(self, record_id: int) -> None:
        """删除业务记录"""
        cursor = self._conn.cursor()
        cursor.execute("DELETE FROM business_records WHERE id = ?", (record_id,))
        self._conn.commit()


class SQLiteDraftRepository(DraftRepository):
    """草稿 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        self._conn = sqlite3.connect(self._DB_DIR / "profit_analysis.db", check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        # 统一 WAL + busy_timeout，缓解并发写锁（项目数据库规范）
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA busy_timeout=5000")
        # Schema is owned by migrations/app/profit_analysis (applied via
        # `python -m backend.src.db.migrations.runner --db data/app/profit_analysis.db --apply`).
        # Inline CREATE TABLE removed in C3 consolidation.

    def get_draft(self, user_id: str) -> Draft | None:
        """获取草稿"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM drafts WHERE userId = ?", (user_id,))
        row = cursor.fetchone()

        if not row:
            return None

        return Draft(
            user_id=row["userId"],
            email=row["email"] or "",
            draft_data=_safe_deserialize(row["draftData"]),
            current_step=row["currentStep"],
            update_time=_safe_fromisoformat(row["updateTime"]),
        )

    def save_draft(self, draft: Draft) -> None:
        """保存草稿"""
        self._conn.execute(
            """
            INSERT OR REPLACE INTO drafts (userId, email, draftData, currentStep, updateTime)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                draft.user_id,
                draft.email,
                json.dumps(draft.draft_data, ensure_ascii=False),
                draft.current_step,
                draft.update_time.isoformat(),
            ),
        )
        self._conn.commit()

    def delete_draft(self, user_id: str) -> None:
        """删除草稿"""
        self._conn.execute("DELETE FROM drafts WHERE userId = ?", (user_id,))
        self._conn.commit()
