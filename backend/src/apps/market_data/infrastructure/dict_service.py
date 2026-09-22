"""
Dict Service Layer
=================
Dict 业务域的服务层。

层级：Service 层
"""

from __future__ import annotations

from backend.src.apps.market_data.infrastructure.dict_repository import DictRepository


class DictService:
    """Dict 业务逻辑编排层。"""

    def __init__(self) -> None:
        self._repo = DictRepository()

    def init_db(self) -> None:
        """初始化数据库。"""
        self._repo.init_db()

    # ── 字典类型 ──────────────────────────────────────────────────────────

    def list_dict_types(
        self,
        name: str | None = None,
        code: str | None = None,
        status: str | None = None,
        page: int = 1,
        size: int = 50,
    ) -> dict:
        """获取字典类型列表。"""
        records, total = self._repo.list_dict_types(name, code, status, page, size)
        return {"records": records, "total": total, "current": page, "size": size}

    def load_all_dicts(self) -> dict:
        """全量加载字典 types + items，供前端启动时初始化缓存。"""
        return self._repo.load_all_dicts()

    def create_dict_type(self, data: dict) -> dict:
        """创建字典类型。"""
        type_id = self._repo.create_dict_type(data)
        return {"data": {"id": type_id}, "message": "创建成功"}

    def update_dict_type(self, type_id: str, data: dict) -> dict:
        """更新字典类型。"""
        self._repo.update_dict_type(type_id, data)
        return {"message": "更新成功"}

    def delete_dict_type(self, type_id: str) -> dict:
        """删除字典类型。"""
        self._repo.delete_dict_type(type_id)
        return {"message": "删除成功"}

    # ── 字典项 ────────────────────────────────────────────────────────────

    def list_dict_items(
        self,
        type_id: str | None = None,
        status: str | None = None,
        page: int = 1,
        size: int = 100,
    ) -> dict:
        """获取字典项列表。"""
        records, total = self._repo.list_dict_items(type_id, status, page, size)
        return {"records": records, "total": total, "current": page, "size": size}

    def create_dict_item(self, data: dict) -> dict:
        """创建字典项。"""
        item_id = self._repo.create_dict_item(data)
        return {"data": {"id": item_id}, "message": "创建成功"}

    def update_dict_item(self, item_id: str, data: dict) -> dict:
        """更新字典项。"""
        self._repo.update_dict_item(item_id, data)
        return {"message": "更新成功"}

    def delete_dict_item(self, item_id: str) -> dict:
        """删除字典项。"""
        self._repo.delete_dict_item(item_id)
        return {"message": "删除成功"}

    def batch_delete_dict_items(self, ids: list[str]) -> dict:
        """批量删除字典项。"""
        if not ids:
            return {"message": "无数据"}
        count = self._repo.batch_delete_dict_items(ids)
        return {"message": f"已删除 {count} 条"}

    # ── 合并查询 ──────────────────────────────────────────────────────────

    def get_all_dicts(self) -> dict:
        """一次查询返回所有字典（登录优化）。"""
        return self._repo.get_all_dicts()


# ── 依赖注入单例 ───────────────────────────────────────────────────────────


_dict_service: DictService | None = None


def get_dict_service() -> DictService:
    """DictService 单例。"""
    global _dict_service
    if _dict_service is None:
        _dict_service = DictService()
    return _dict_service


# ── 迁移辅助 ───────────────────────────────────────────────────────────────


def init_dict_db() -> None:
    """初始化数据库（向后兼容）。"""
    repo = DictRepository()
    repo.init_db()
