"""代码生成器上下文 - 命令处理器"""

from datetime import datetime, timezone
from typing import Any

from ..domain.entities import ColumnConfig, GenConfig, GenHistory
from ..domain.repositories import GenConfigRepository, GenHistoryRepository
from ..domain.services import CodeGenDomainService
from ..infrastructure.db_introspector import DBIntrospector
from ..infrastructure.template_engine import TemplateEngine
from .commands import (
    BuildCodeCommand,
    CreateGenConfigCommand,
    CreateTableCommand,
    DeleteGenConfigCommand,
    ExecuteDDLCommand,
    SyncFieldsCommand,
    UpdateGenConfigCommand,
)


class CodeGenCommandHandler:
    """代码生成命令处理器"""

    def __init__(
        self,
        config_repo: GenConfigRepository,
        history_repo: GenHistoryRepository | None = None,
    ):
        self._config_repo = config_repo
        self._history_repo = history_repo
        self._template_engine = TemplateEngine()
        self._introspector = DBIntrospector()

    def handle_create(self, command: CreateGenConfigCommand) -> dict:
        """处理创建/保存配置"""
        errors = CodeGenDomainService.validate_config(
            GenConfig(table_name=command.table_name, template_type=command.template_type)
        )
        if errors:
            return {"success": False, "error": "; ".join(errors), "code": 400}

        existing = self._config_repo.get_by_table_name(command.table_name)
        if existing:
            config = GenConfig.from_dict(existing.to_dict())
            config.table_comment = command.table_comment or config.table_comment
            config.class_name = command.class_name or config.class_name
            config.module_name = command.module_name or config.module_name
            config.business_name = command.business_name or config.business_name
            config.function_name = command.function_name or config.function_name
            config.author = command.author or config.author
            config.template_type = command.template_type or config.template_type
            config.columns = command.columns and [ColumnConfig.from_dict(c) for c in command.columns] or config.columns
            config.updated_at = datetime.now(timezone.utc)
            self._config_repo.update(config.id, config.to_dict())
            return {"data": {"id": config.id}, "message": "配置更新成功", "success": True}

        config = GenConfig(
            table_name=command.table_name,
            table_comment=command.table_comment,
            class_name=command.class_name,
            module_name=command.module_name,
            business_name=command.business_name,
            function_name=command.function_name,
            author=command.author,
            template_type=command.template_type,
            columns=[ColumnConfig.from_dict(c) for c in command.columns] if command.columns else [],
        )
        config_id = self._config_repo.create(config)
        return {"data": {"id": config_id}, "message": "配置保存成功", "success": True}

    def handle_update(self, command: UpdateGenConfigCommand) -> dict:
        """处理更新配置"""
        config = self._config_repo.get_by_id(command.config_id)
        if not config:
            return {"success": False, "error": "配置不存在", "code": 404}

        data: dict[str, Any] = {}
        if command.table_name:
            data["tableName"] = command.table_name
        if command.table_comment:
            data["tableComment"] = command.table_comment
        if command.class_name:
            data["className"] = command.class_name
        if command.module_name:
            data["moduleName"] = command.module_name
        if command.business_name:
            data["businessName"] = command.business_name
        if command.function_name:
            data["functionName"] = command.function_name
        if command.author:
            data["author"] = command.author
        if command.template_type:
            data["templateType"] = command.template_type
        if command.columns:
            data["columns"] = command.columns

        data["updatedAt"] = datetime.now(timezone.utc).isoformat()
        self._config_repo.update(command.config_id, data)
        return {"message": "配置更新成功", "success": True}

    def handle_delete(self, command: DeleteGenConfigCommand) -> dict:
        """处理删除配置"""
        config = self._config_repo.get_by_id(command.config_id)
        if not config:
            return {"success": False, "error": "配置不存在", "code": 404}

        self._config_repo.delete(command.config_id)
        return {"message": "配置删除成功", "success": True}

    def handle_preview(self, command: BuildCodeCommand) -> dict:
        """处理预览代码"""
        config = self._config_repo.get_by_table_name(command.table_name)
        if not config:
            return {"success": False, "error": "配置不存在", "code": 404}

        preview_files = self._template_engine.render_all(config, template_type=command.template_type, preview=True)
        return {"data": preview_files, "success": True}

    def handle_build(self, command: BuildCodeCommand) -> dict:
        """处理执行代码生成"""
        config = self._config_repo.get_by_table_name(command.table_name)
        if not config:
            return {"success": False, "error": "配置不存在", "code": 404}

        generated_files = self._template_engine.render_all(config, template_type=command.template_type, preview=False)

        file_list = list(generated_files.keys())

        if self._history_repo:
            history = GenHistory(
                table_name=command.table_name,
                gen_type=command.template_type,
                file_list=file_list,
            )
            self._history_repo.create(history)

        return {
            "data": {
                "fileList": file_list,
                "count": len(file_list),
                "tableName": command.table_name,
            },
            "message": f"成功生成 {len(file_list)} 个文件",
            "success": True,
        }

    def handle_create_table(self, command: CreateTableCommand) -> dict:
        """处理创建表"""
        try:
            self._introspector.create_table(command.table_name, command.table_comment, command.columns)
            return {"message": f"表 {command.table_name} 创建成功", "success": True}
        except Exception as e:
            return {"success": False, "error": f"创建表失败: {e}", "code": 500}

    def handle_sync_fields(self, command: SyncFieldsCommand) -> dict:
        """处理同步字段"""
        try:
            columns = self._introspector.get_columns(command.table_name)
            inferred = CodeGenDomainService.infer_column_types(columns)

            existing = self._config_repo.get_by_table_name(command.table_name)
            if existing:
                self._config_repo.update(existing.id, {"columns": inferred})
                return {"data": inferred, "message": "字段同步成功", "success": True}
            return {"data": inferred, "message": "字段获取成功（未关联配置）", "success": True}
        except Exception as e:
            return {"success": False, "error": f"同步字段失败: {e}", "code": 500}

    def handle_execute_ddl(self, command: ExecuteDDLCommand) -> dict:
        """处理执行 DDL"""
        try:
            self._introspector.execute_ddl(command.ddl)
            return {"message": "DDL 执行成功", "success": True}
        except Exception as e:
            return {"success": False, "error": f"DDL 执行失败: {e}", "code": 500}
