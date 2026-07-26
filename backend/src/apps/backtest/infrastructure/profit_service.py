"""
Profit Service Layer
==================
Profit 业务域的服务层。

层级：Service 层
"""

from __future__ import annotations

from backend.repositories.profit_repository import ProfitRepository


class ProfitService:
    """Profit 业务逻辑编排层。"""

    def __init__(self) -> None:
        self._repo = ProfitRepository()

    def init_db(self) -> None:
        """初始化数据库。"""
        self._repo.init_db()

    # ── 业务记录 ───────────────────────────────────────────────────────────

    def list_records(
        self,
        user_id: str,
        is_admin: bool,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        """获取业务记录列表。"""
        records, total = self._repo.list_records(user_id, is_admin, keyword, page, page_size)
        return {"records": records, "total": total, "success": True, "data": records}

    def create_record(self, user_id: str, email: str, name: str, business_data: dict) -> dict:
        """创建业务记录。"""
        record_id = self._repo.create_record(user_id, email, name, business_data)
        return {"data": {"id": record_id}, "message": "创建成功", "success": True}

    def update_record(
        self, record_id: int, record_user_id: str, user_id: str, is_admin: bool, business_data: dict
    ) -> dict:
        """更新业务记录。"""
        if not is_admin and record_user_id != user_id:
            return {"error": "无权限操作他人记录", "code": 403}
        self._repo.update_record(record_id, business_data)
        return {"message": "更新成功", "success": True}

    def delete_record(self, record_id: int, record_user_id: str, user_id: str, is_admin: bool) -> dict:
        """删除业务记录。"""
        if not is_admin and record_user_id != user_id:
            return {"error": "无权限操作他人记录", "code": 403}
        self._repo.delete_record(record_id)
        return {"message": "删除成功", "success": True}

    def delete_all_records(self, user_id: str, is_admin: bool) -> dict:
        """清空全部业务记录（仅管理员）。"""
        if not is_admin:
            return {"error": "仅管理员可清空全部记录", "code": 403}
        count = self._repo.delete_all_records()
        return {"message": f"已删除 {count} 条业务记录", "success": True, "deleted": count}

    # ── 草稿 ───────────────────────────────────────────────────────────────

    def get_draft(self, user_id: str) -> dict:
        """获取草稿。"""
        draft = self._repo.get_draft(user_id)
        return {"data": draft}

    def save_draft(self, user_id: str, email: str, draft_data: dict, current_step: int) -> dict:
        """保存草稿。"""
        self._repo.save_draft(user_id, email, draft_data, current_step)
        return {"data": {}, "message": "草稿保存成功", "success": True}

    def delete_draft(self, user_id: str) -> dict:
        """删除草稿。"""
        self._repo.delete_draft(user_id)
        return {"message": "草稿已删除", "success": True}


# ── 依赖注入单例 ────────────────────────────────────────────────────────────


_profit_service: ProfitService | None = None


def get_profit_service() -> ProfitService:
    """ProfitService 单例。"""
    global _profit_service
    if _profit_service is None:
        _profit_service = ProfitService()
    return _profit_service


# ── 迁移辅助 ───────────────────────────────────────────────────────────────


def init_profit_db() -> None:
    """初始化数据库（向后兼容）。"""
    repo = ProfitRepository()
    repo.init_db()
