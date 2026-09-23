"""经营分析上下文 - 仓储实现"""

import ast
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any


def _safe_deserialize(value: str | None) -> dict:
    """安全反序列化存储的 dict 字符串（Python repr 格式）。

    优先尝试 ast.literal_eval（安全解析 Python 字面量），
    失败时回退到 json.loads 兼容 JSON 格式。
    """
    if not value:
        return {}
    try:
        return ast.literal_eval(value)
    except (ValueError, SyntaxError):
        import json as _json

        try:
            return _json.loads(value)
        except (_json.JSONDecodeError, TypeError):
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

from ..domain.entities import BreakEvenScenario, BusinessRecord, Draft
from ..domain.repositories import (
    BreakEvenScenarioRepository,
    BusinessRecordRepository,
    DraftRepository,
)


class SQLiteBusinessRecordRepository(BusinessRecordRepository):
    """业务记录 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        self._conn = sqlite3.connect(self._DB_DIR / "profit_analysis.db", check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        """初始化数据库"""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS business_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                userId TEXT NOT NULL,
                userEmail TEXT,
                userName TEXT,
                businessData TEXT,
                createTime TEXT NOT NULL,
                updateTime TEXT NOT NULL
            )
        """)
        self._conn.commit()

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
        total = cursor.fetchone()[0]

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
                str(record.business_data),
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
            (str(data), datetime.now().isoformat(), record_id),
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
        self._init_db()

    def _init_db(self) -> None:
        """初始化数据库"""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS drafts (
                userId TEXT PRIMARY KEY,
                email TEXT,
                draftData TEXT,
                currentStep INTEGER DEFAULT 0,
                updateTime TEXT NOT NULL
            )
        """)
        self._conn.commit()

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
                str(draft.draft_data),
                draft.current_step,
                draft.update_time.isoformat(),
            ),
        )
        self._conn.commit()

    def delete_draft(self, user_id: str) -> None:
        """删除草稿"""
        self._conn.execute("DELETE FROM drafts WHERE userId = ?", (user_id,))
        self._conn.commit()


class SQLiteBreakEvenScenarioRepository(BreakEvenScenarioRepository):
    """盈亏平衡方案 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        self._conn = sqlite3.connect(self._DB_DIR / "unified.db", check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        """初始化数据库"""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS break_even_scenarios (
                id TEXT PRIMARY KEY,
                userId TEXT NOT NULL,
                name TEXT,
                params TEXT,
                results TEXT,
                createdAt TEXT NOT NULL,
                updatedAt TEXT NOT NULL
            )
        """)
        self._conn.commit()

    def list_scenarios(self, user_id: str) -> list[BreakEvenScenario]:
        """获取方案列表"""
        cursor = self._conn.cursor()
        cursor.execute(
            "SELECT * FROM break_even_scenarios WHERE userId = ? ORDER BY updatedAt DESC",
            (user_id,),
        )
        rows = cursor.fetchall()

        scenarios = []
        for row in rows:
            scenarios.append(
                BreakEvenScenario(
                    id=row["id"],
                    user_id=row["userId"],
                    name=row["name"] or "",
                    params=_safe_deserialize(row["params"]),
                    results=_safe_deserialize(row["results"]),
                    created_at=_safe_fromisoformat(row["createdAt"]),
                    updated_at=_safe_fromisoformat(row["updatedAt"]),
                )
            )

        return scenarios

    def get_scenario(self, user_id: str, scenario_id: str) -> BreakEvenScenario | None:
        """获取单个方案"""
        cursor = self._conn.cursor()
        cursor.execute(
            "SELECT * FROM break_even_scenarios WHERE id = ? AND userId = ?",
            (scenario_id, user_id),
        )
        row = cursor.fetchone()

        if not row:
            return None

        return BreakEvenScenario(
            id=row["id"],
            user_id=row["userId"],
            name=row["name"] or "",
            params=_safe_deserialize(row["params"]),
            results=_safe_deserialize(row["results"]),
            created_at=_safe_fromisoformat(row["createdAt"]),
            updated_at=_safe_fromisoformat(row["updatedAt"]),
        )

    def create_scenario(self, scenario: BreakEvenScenario) -> str:
        """创建方案"""
        self._conn.execute(
            """
            INSERT INTO break_even_scenarios (id, userId, name, params, results, createdAt, updatedAt)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                scenario.id,
                scenario.user_id,
                scenario.name,
                str(scenario.params),
                str(scenario.results),
                scenario.created_at.isoformat(),
                scenario.updated_at.isoformat(),
            ),
        )
        self._conn.commit()
        return scenario.id

    def update_scenario(self, user_id: str, scenario_id: str, data: dict[str, Any]) -> None:
        """更新方案"""
        set_clauses = []
        params = []

        for key, value in data.items():
            db_key = {"name": "name", "params": "params", "results": "results"}.get(key, key)
            set_clauses.append(f"{db_key} = ?")
            params.append(str(value) if isinstance(value, dict) else value)

        set_clauses.append("updatedAt = ?")
        params.append(datetime.now().isoformat())

        params.extend([scenario_id, user_id])

        self._conn.execute(
            f"UPDATE break_even_scenarios SET {', '.join(set_clauses)} WHERE id = ? AND userId = ?",
            params,
        )
        self._conn.commit()

    def delete_scenario(self, user_id: str, scenario_id: str) -> None:
        """删除方案"""
        self._conn.execute(
            "DELETE FROM break_even_scenarios WHERE id = ? AND userId = ?",
            (scenario_id, user_id),
        )
        self._conn.commit()
