"""{{ module_name }} 上下文 - 查询处理器"""

from ..domain.repositories import {{ class_name }}Repository
from .queries import (
    Get{{ class_name }}ByIdQuery,
    List{{ class_name }}Query,
)


class {{ class_name }}QueryHandler:
    """{{ table_comment }}查询处理器"""

    def __init__(self, repo: {{ class_name }}Repository):
        self._repo = repo

    def handle_get_by_id(self, query: Get{{ class_name }}ByIdQuery) -> dict:
        """处理根据ID获取"""
        entity = self._repo.get_by_id(query.{{ class_name|lower }}_id)
        if not entity:
            return {"success": False, "error": "不存在", "code": 404}
        return {"data": entity.to_dict(), "success": True}

    def handle_list(self, query: List{{ class_name }}Query) -> dict:
        """处理获取列表"""
        items, total = self._repo.list_items(
            keyword=query.keyword,
            page=query.page,
            page_size=query.page_size,
        )
        return {
            "data": [i.to_dict() for i in items],
            "total": total,
            "page": query.page,
            "pageSize": query.page_size,
            "success": True,
        }
