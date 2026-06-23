"""数据中心上下文 - 命令处理器"""

import uuid

from ..domain.entities import DataSource, DataSyncTask, DataTable
from ..domain.repositories import (
    DataSourceRepository,
    DataSyncTaskRepository,
    DataTableRepository,
)
from .commands import (
    ActivateDataSourceCommand,
    CompleteSyncTaskCommand,
    CreateDataSourceCommand,
    CreateDataTableCommand,
    CreateSyncTaskCommand,
    DeactivateDataSourceCommand,
    DeleteDataSourceCommand,
    DeleteDataTableCommand,
    DeleteSyncTaskCommand,
    FailSyncTaskCommand,
    StartSyncTaskCommand,
    UpdateDataSourceCommand,
    UpdateDataTableCommand,
    UpdateSyncTaskCommand,
)


class DataSourceCommandHandler:
    """数据源命令处理器"""

    def __init__(self, source_repo: DataSourceRepository):
        self._source_repo = source_repo

    def handle_create(self, command: CreateDataSourceCommand) -> dict:
        """处理创建数据源"""
        # 检查名称是否已存在
        existing = self._source_repo.get_source_by_name(command.name, command.owner_id)
        if existing:
            return {"success": False, "error": "数据源名称已存在", "code": 400}

        source = DataSource(
            id=str(uuid.uuid4()),
            name=command.name,
            type=command.type,
            config=command.config,
            description=command.description,
            owner_id=command.owner_id,
        )
        source_id = self._source_repo.create_source(source)
        return {"data": {"id": source_id}, "message": "数据源创建成功", "success": True}

    def handle_update(self, command: UpdateDataSourceCommand) -> dict:
        """处理更新数据源"""
        source = self._source_repo.get_source(command.source_id)
        if not source:
            return {"success": False, "error": "数据源不存在", "code": 404}

        # 检查权限
        if not command.is_admin and source.owner_id != command.request_user_id:
            return {"success": False, "error": "无权限操作此数据源", "code": 403}

        data = {}
        if command.name is not None:
            data["name"] = command.name
        if command.type is not None:
            data["type"] = command.type
        if command.config is not None:
            data["config"] = command.config
        if command.description is not None:
            data["description"] = command.description
        if command.is_active is not None:
            data["isActive"] = command.is_active

        self._source_repo.update_source(command.source_id, data)
        return {"message": "数据源更新成功", "success": True}

    def handle_delete(self, command: DeleteDataSourceCommand) -> dict:
        """处理删除数据源"""
        source = self._source_repo.get_source(command.source_id)
        if not source:
            return {"success": False, "error": "数据源不存在", "code": 404}

        # 检查权限
        if not command.is_admin and source.owner_id != command.request_user_id:
            return {"success": False, "error": "无权限操作此数据源", "code": 403}

        self._source_repo.delete_source(command.source_id)
        return {"message": "数据源删除成功", "success": True}

    def handle_activate(self, command: ActivateDataSourceCommand) -> dict:
        """处理激活数据源"""
        source = self._source_repo.get_source(command.source_id)
        if not source:
            return {"success": False, "error": "数据源不存在", "code": 404}

        source.activate()
        self._source_repo.update_source(command.source_id, {"isActive": True})
        return {"message": "数据源已激活", "success": True}

    def handle_deactivate(self, command: DeactivateDataSourceCommand) -> dict:
        """处理停用数据源"""
        source = self._source_repo.get_source(command.source_id)
        if not source:
            return {"success": False, "error": "数据源不存在", "code": 404}

        source.deactivate()
        self._source_repo.update_source(command.source_id, {"isActive": False})
        return {"message": "数据源已停用", "success": True}


class DataTableCommandHandler:
    """数据表命令处理器"""

    def __init__(self, table_repo: DataTableRepository):
        self._table_repo = table_repo

    def handle_create(self, command: CreateDataTableCommand) -> dict:
        """处理创建数据表记录"""
        table = DataTable(
            id=str(uuid.uuid4()),
            source_id=command.source_id,
            name=command.name,
            schema_name=command.schema_name,
            columns=command.columns or [],
            row_count=command.row_count,
            size_bytes=command.size_bytes,
        )
        table_id = self._table_repo.create_table(table)
        return {"data": {"id": table_id}, "message": "数据表记录创建成功", "success": True}

    def handle_update(self, command: UpdateDataTableCommand) -> dict:
        """处理更新数据表"""
        table = self._table_repo.get_table(command.table_id)
        if not table:
            return {"success": False, "error": "数据表不存在", "code": 404}

        data = {}
        if command.columns is not None:
            data["columns"] = command.columns
        if command.row_count is not None:
            data["rowCount"] = command.row_count
        if command.size_bytes is not None:
            data["sizeBytes"] = command.size_bytes
        if command.status is not None:
            data["status"] = command.status

        self._table_repo.update_table(command.table_id, data)
        return {"message": "数据表更新成功", "success": True}

    def handle_delete(self, command: DeleteDataTableCommand) -> dict:
        """处理删除数据表记录"""
        table = self._table_repo.get_table(command.table_id)
        if not table:
            return {"success": False, "error": "数据表不存在", "code": 404}

        self._table_repo.delete_table(command.table_id)
        return {"message": "数据表记录删除成功", "success": True}


class SyncTaskCommandHandler:
    """同步任务命令处理器"""

    def __init__(self, task_repo: DataSyncTaskRepository):
        self._task_repo = task_repo

    def handle_create(self, command: CreateSyncTaskCommand) -> dict:
        """处理创建同步任务"""
        task = DataSyncTask(
            id=str(uuid.uuid4()),
            source_id=command.source_id,
            table_name=command.table_name,
            sync_config=command.sync_config,
        )
        task_id = self._task_repo.create_task(task)
        return {"data": {"id": task_id}, "message": "同步任务创建成功", "success": True}

    def handle_update(self, command: UpdateSyncTaskCommand) -> dict:
        """处理更新同步任务"""
        task = self._task_repo.get_task(command.task_id)
        if not task:
            return {"success": False, "error": "同步任务不存在", "code": 404}

        data = {}
        if command.status is not None:
            data["status"] = command.status
        if command.records_synced is not None:
            data["recordsSynced"] = command.records_synced
        if command.error_message is not None:
            data["errorMessage"] = command.error_message
        if command.start_time is not None:
            data["startTime"] = command.start_time
        if command.end_time is not None:
            data["endTime"] = command.end_time

        self._task_repo.update_task(command.task_id, data)
        return {"message": "同步任务更新成功", "success": True}

    def handle_delete(self, command: DeleteSyncTaskCommand) -> dict:
        """处理删除同步任务"""
        task = self._task_repo.get_task(command.task_id)
        if not task:
            return {"success": False, "error": "同步任务不存在", "code": 404}

        self._task_repo.delete_task(command.task_id)
        return {"message": "同步任务删除成功", "success": True}

    def handle_start(self, command: StartSyncTaskCommand) -> dict:
        """处理开始同步任务"""
        task = self._task_repo.get_task(command.task_id)
        if not task:
            return {"success": False, "error": "同步任务不存在", "code": 404}

        task.start()
        self._task_repo.update_task(
            command.task_id,
            {
                "status": "running",
                "startTime": task.start_time.isoformat() if task.start_time else None,
            },
        )
        return {"message": "同步任务已开始", "success": True}

    def handle_complete(self, command: CompleteSyncTaskCommand) -> dict:
        """处理完成同步任务"""
        task = self._task_repo.get_task(command.task_id)
        if not task:
            return {"success": False, "error": "同步任务不存在", "code": 404}

        task.complete(command.records_synced)
        self._task_repo.update_task(
            command.task_id,
            {
                "status": "success",
                "recordsSynced": command.records_synced,
                "endTime": task.end_time.isoformat() if task.end_time else None,
            },
        )
        return {"message": "同步任务已完成", "success": True}

    def handle_fail(self, command: FailSyncTaskCommand) -> dict:
        """处理同步任务失败"""
        task = self._task_repo.get_task(command.task_id)
        if not task:
            return {"success": False, "error": "同步任务不存在", "code": 404}

        task.fail(command.error_message)
        self._task_repo.update_task(
            command.task_id,
            {
                "status": "failed",
                "errorMessage": command.error_message,
                "endTime": task.end_time.isoformat() if task.end_time else None,
            },
        )
        return {"message": "同步任务已标记为失败", "success": True}
