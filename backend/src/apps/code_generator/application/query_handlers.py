"""代码生成器上下文 - 查询处理器"""

from ..domain.repositories import GenConfigRepository, GenHistoryRepository
from ..domain.services import CodeGenDomainService
from ..infrastructure.db_introspector import DBIntrospector
from .queries import (
    GetColumnListQuery,
    GetGenConfigQuery,
    GetSelectsQuery,
    GetTableListQuery,
    ListGenHistoryQuery,
)


class CodeGenQueryHandler:
    """代码生成查询处理器"""

    def __init__(
        self,
        config_repo: GenConfigRepository,
        history_repo: GenHistoryRepository | None = None,
    ):
        self._config_repo = config_repo
        self._history_repo = history_repo
        self._introspector = DBIntrospector()

    def handle_get_selects(self, query: GetSelectsQuery) -> dict:
        """处理获取选项"""
        return {"data": CodeGenDomainService.get_select_options(), "success": True}

    def handle_get_table_list(self, query: GetTableListQuery) -> dict:
        """处理获取表列表"""
        tables = self._introspector.get_tables(query.keyword)
        return {"data": tables, "success": True}

    def handle_get_column_list(self, query: GetColumnListQuery) -> dict:
        """处理获取字段列表"""
        columns = self._introspector.get_columns(query.table_name)
        inferred = CodeGenDomainService.infer_column_types(columns)
        return {"data": inferred, "success": True}

    def handle_get_config(self, query: GetGenConfigQuery) -> dict:
        """处理获取配置详情"""
        config = self._config_repo.get_by_id(query.config_id)
        if not config:
            return {"success": False, "error": "配置不存在", "code": 404}
        return {"data": config.to_dict(), "success": True}

    def handle_list_history(self, query: ListGenHistoryQuery) -> dict:
        """处理获取生成历史列表"""
        if not self._history_repo:
            return {"data": [], "total": 0, "success": True}

        histories, total = self._history_repo.list_histories(
            table_name=query.table_name,
            page=query.page,
            page_size=query.page_size,
        )
        return {
            "data": [h.to_dict() for h in histories],
            "total": total,
            "page": query.page,
            "pageSize": query.page_size,
            "success": True,
        }
