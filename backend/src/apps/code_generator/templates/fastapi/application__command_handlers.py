"""{{ module_name }} 上下文 - 命令处理器"""

from typing import Any

from ..domain.entities import {{ class_name }}
from ..domain.repositories import {{ class_name }}Repository
from ..domain.services import {{ class_name }}DomainService
from .commands import (
    Create{{ class_name }}Command,
    Delete{{ class_name }}Command,
    Update{{ class_name }}Command,
)


class {{ class_name }}CommandHandler:
    """{{ table_comment }}命令处理器"""

    def __init__(self, repo: {{ class_name }}Repository):
        self._repo = repo

    def handle_create(self, command: Create{{ class_name }}Command) -> dict:
        """处理创建"""
        errors = {{ class_name }}DomainService.validate({{ class_name }}(name=command.name))
        if errors:
            return {"success": False, "error": "; ".join(errors), "code": 400}

        entity = {{ class_name }}(name=command.name, description=command.description)
        entity_id = self._repo.create(entity)
        return {"data": {"id": entity_id}, "message": "创建成功", "success": True}

    def handle_update(self, command: Update{{ class_name }}Command) -> dict:
        """处理更新"""
        entity = self._repo.get_by_id(command.{{ class_name|lower }}_id)
        if not entity:
            return {"success": False, "error": "不存在", "code": 404}

        data: dict[str, Any] = {}
        if command.name is not None:
            data["name"] = command.name
        if command.description is not None:
            data["description"] = command.description

        self._repo.update(command.{{ class_name|lower }}_id, data)
        return {"message": "更新成功", "success": True}

    def handle_delete(self, command: Delete{{ class_name }}Command) -> dict:
        """处理删除"""
        entity = self._repo.get_by_id(command.{{ class_name|lower }}_id)
        if not entity:
            return {"success": False, "error": "不存在", "code": 404}

        self._repo.delete(command.{{ class_name|lower }}_id)
        return {"message": "删除成功", "success": True}
