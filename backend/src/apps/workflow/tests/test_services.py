"""workflow 服务层测试

使用 mock 替代真实数据库连接（get_sync_session）和节点加载器，
测试 WorkflowService 的 CRUD、校验、队列状态、节点发现等业务逻辑。
"""

from __future__ import annotations

from contextlib import contextmanager
from unittest.mock import MagicMock, patch

from backend.src.apps.workflow.infrastructure.workflow_service import (
    WorkflowService,
)

# ── 辅助：mock get_sync_session 上下文管理器 ─────────────────────────────────


@contextmanager
def mock_workflow_session():
    """Mock workflow_service 模块中的 get_sync_session，返回 mock session。

    Yields:
        mock_session: MagicMock 数据库会话
    """
    session = MagicMock()
    with patch("backend.src.apps.workflow.infrastructure.workflow_service.get_sync_session") as mock_get:
        mock_get.return_value.__enter__.return_value = session
        mock_get.return_value.__exit__.return_value = False
        yield session


def _make_orm(to_dict_value=None):
    """创建一个 mock ORM 对象，to_dict 返回指定值。"""
    orm = MagicMock()
    orm.to_dict.return_value = to_dict_value or {}
    return orm


# ── create_workflow ──────────────────────────────────────────────────────────


class TestCreateWorkflow:
    """创建工作流测试"""

    async def test_create_success(self):
        service = WorkflowService()
        with (
            mock_workflow_session() as session,
            patch("backend.src.apps.workflow.infrastructure.workflow_service.WorkflowORM") as mock_orm_cls,
        ):
            mock_orm = _make_orm({"id": "wf-001", "name": "测试工作流"})
            mock_orm_cls.return_value = mock_orm

            result = await service.create_workflow("user-001", {"name": "测试工作流", "description": "desc"})

        assert result["code"] == 0
        assert result["message"] == "created"
        assert result["data"]["name"] == "测试工作流"
        session.add.assert_called_once_with(mock_orm)

    async def test_create_default_name(self):
        """未提供 name 时应使用默认值。"""
        service = WorkflowService()
        with (
            mock_workflow_session(),
            patch("backend.src.apps.workflow.infrastructure.workflow_service.WorkflowORM") as mock_orm_cls,
        ):
            mock_orm = _make_orm({"name": "未命名工作流"})
            mock_orm_cls.return_value = mock_orm

            result = await service.create_workflow("user-001", {})

        assert result["code"] == 0
        # 验证 WorkflowORM 构造时使用了默认名
        _args, kwargs = mock_orm_cls.call_args
        assert kwargs["name"] == "未命名工作流"


# ── get_workflow ─────────────────────────────────────────────────────────────


class TestGetWorkflow:
    """获取工作流详情测试"""

    async def test_get_found(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            mock_orm = _make_orm({"id": "wf-001", "name": "found"})
            session.query.return_value.filter.return_value.first.return_value = mock_orm

            result = await service.get_workflow("user-001", "wf-001")

        assert result["code"] == 0
        assert result["data"]["id"] == "wf-001"

    async def test_get_not_found(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            session.query.return_value.filter.return_value.first.return_value = None

            result = await service.get_workflow("user-001", "nonexistent")

        assert result["code"] == 1
        assert result["message"] == "workflow not found"


# ── update_workflow ──────────────────────────────────────────────────────────


class TestUpdateWorkflow:
    """更新工作流测试"""

    async def test_update_found(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            mock_orm = MagicMock()
            mock_orm.to_dict.return_value = {"id": "wf-001", "version": 2}
            session.query.return_value.filter.return_value.first.return_value = mock_orm

            result = await service.update_workflow("user-001", "wf-001", {"name": "新名称", "graph_json": "{}"})

        assert result["code"] == 0
        assert result["message"] == "updated"
        assert mock_orm.name == "新名称"

    async def test_update_not_found(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            session.query.return_value.filter.return_value.first.return_value = None

            result = await service.update_workflow("user-001", "nonexistent", {"name": "x"})

        assert result["code"] == 1

    async def test_update_graph_json_increments_version(self):
        """更新 graph_json 时应递增 version。"""
        service = WorkflowService()
        with mock_workflow_session() as session:
            mock_orm = MagicMock()
            mock_orm.version = 1
            mock_orm.to_dict.return_value = {"version": 2}
            session.query.return_value.filter.return_value.first.return_value = mock_orm

            await service.update_workflow("user-001", "wf-001", {"graph_json": "{}"})

        assert mock_orm.version == 2


# ── delete_workflow ──────────────────────────────────────────────────────────


class TestDeleteWorkflow:
    """删除工作流测试"""

    async def test_delete_found(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            mock_orm = MagicMock()
            session.query.return_value.filter.return_value.first.return_value = mock_orm

            result = await service.delete_workflow("user-001", "wf-001")

        assert result["code"] == 0
        assert result["message"] == "deleted"
        session.delete.assert_called_once_with(mock_orm)

    async def test_delete_not_found(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            session.query.return_value.filter.return_value.first.return_value = None

            result = await service.delete_workflow("user-001", "nonexistent")

        assert result["code"] == 1


# ── list_workflows ───────────────────────────────────────────────────────────


class TestListWorkflows:
    """列出工作流测试"""

    async def test_list_returns_paginated(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            mock_query = MagicMock()
            session.query.return_value = mock_query
            mock_query.filter.return_value.order_by.return_value.count.return_value = 5
            items = [_make_orm({"id": f"wf-{i}"}) for i in range(2)]
            mock_query.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = items

            result = await service.list_workflows("user-001", limit=10, offset=0)

        assert result["code"] == 0
        assert result["data"]["total"] == 5
        assert len(result["data"]["items"]) == 2


# ── copy_workflow ────────────────────────────────────────────────────────────


class TestCopyWorkflow:
    """复制工作流测试"""

    async def test_copy_found(self):
        service = WorkflowService()
        with (
            mock_workflow_session() as session,
            patch("backend.src.apps.workflow.infrastructure.workflow_service.WorkflowORM") as mock_orm_cls,
        ):
            original = MagicMock()
            original.name = "原工作流"
            original.description = "desc"
            original.graph_json = "{}"
            session.query.return_value.filter.return_value.first.return_value = original

            new_orm = _make_orm({"id": "wf-002", "name": "原工作流 - 副本"})
            mock_orm_cls.return_value = new_orm

            result = await service.copy_workflow("user-001", "wf-001", None)

        assert result["code"] == 0
        assert result["message"] == "copied"
        _args, kwargs = mock_orm_cls.call_args
        assert kwargs["name"] == "原工作流 - 副本"

    async def test_copy_not_found(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            session.query.return_value.filter.return_value.first.return_value = None

            result = await service.copy_workflow("user-001", "nonexistent", "新名称")

        assert result["code"] == 1

    async def test_copy_with_custom_name(self):
        service = WorkflowService()
        with (
            mock_workflow_session() as session,
            patch("backend.src.apps.workflow.infrastructure.workflow_service.WorkflowORM") as mock_orm_cls,
        ):
            original = MagicMock()
            original.name = "原工作流"
            session.query.return_value.filter.return_value.first.return_value = original
            mock_orm_cls.return_value = _make_orm({"name": "自定义名"})

            await service.copy_workflow("user-001", "wf-001", "自定义名")

        _args, kwargs = mock_orm_cls.call_args
        assert kwargs["name"] == "自定义名"


# ── save_as_template ─────────────────────────────────────────────────────────


class TestSaveAsTemplate:
    """保存为模板测试"""

    async def test_save_as_template_success(self):
        service = WorkflowService()
        with (
            mock_workflow_session() as session,
            patch("backend.src.apps.workflow.infrastructure.workflow_service.WorkflowORM") as mock_orm_cls,
        ):
            original = MagicMock()
            original.name = "工作流"
            original.description = "desc"
            original.graph_json = "{}"
            session.query.return_value.filter.return_value.first.return_value = original
            mock_orm_cls.return_value = _make_orm({"id": "tpl-001"})

            result = await service.save_as_template("user-001", "wf-001", "模板名", "模板描述")

        assert result["code"] == 0
        assert result["message"] == "saved as template"
        _args, kwargs = mock_orm_cls.call_args
        assert kwargs["is_template"] == 1


# ── list_templates ───────────────────────────────────────────────────────────


class TestListTemplates:
    """列出模板测试"""

    async def test_list_templates_returns_paginated(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            mock_query = MagicMock()
            session.query.return_value = mock_query
            mock_query.filter.return_value.order_by.return_value.count.return_value = 1
            mock_query.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [
                _make_orm({"id": "tpl-001"})
            ]

            result = await service.list_templates("user-001", limit=10, offset=0)

        assert result["code"] == 0
        assert result["data"]["total"] == 1


# ── validate_workflow ────────────────────────────────────────────────────────


class TestValidateWorkflow:
    """校验工作流测试"""

    async def test_validate_not_found(self):
        """工作流不存在时应返回 code=1。"""
        service = WorkflowService()
        with mock_workflow_session() as session:
            session.query.return_value.filter.return_value.first.return_value = None

            result = await service.validate_workflow("user-001", "nonexistent")

        assert result["code"] == 1
        assert result["message"] == "workflow not found"

    async def test_validate_found_calls_executor(self):
        """工作流存在时应调用 executor.validate_workflow。"""
        service = WorkflowService()
        with (
            mock_workflow_session() as session,
            patch("backend.src.apps.workflow.infrastructure.workflow_service._executor") as mock_executor,
        ):
            session.query.return_value.filter.return_value.first.return_value = MagicMock()
            mock_executor.validate_workflow.return_value = {"valid": True, "errors": [], "warnings": []}

            result = await service.validate_workflow("user-001", "wf-001")

        assert result["code"] == 0
        assert result["data"]["valid"] is True


# ── get_queue_status ─────────────────────────────────────────────────────────


class TestGetQueueStatus:
    """执行队列状态测试"""

    async def test_queue_status(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            mock_query = MagicMock()
            session.query.return_value = mock_query
            mock_query.filter.return_value.count.return_value = 1

            result = await service.get_queue_status("user-001")

        assert result["code"] == 0
        assert "user" in result["data"]
        assert "global_running" in result["data"]
        assert result["data"]["user"]["max_concurrent"] == 2


# ── cancel_workflow_run ──────────────────────────────────────────────────────


class TestCancelWorkflowRun:
    """取消工作流运行测试"""

    async def test_cancel_running(self):
        service = WorkflowService()
        with (
            mock_workflow_session() as session,
            patch("backend.src.apps.workflow.infrastructure.workflow_service.WorkflowExecutor") as mock_executor_cls,
        ):
            mock_run = MagicMock()
            mock_run.status = "running"
            session.query.return_value.filter.return_value.first.return_value = mock_run

            result = await service.cancel_workflow_run("user-001", "run-001")

        assert result["code"] == 0
        assert result["message"] == "取消请求已发送"
        mock_executor_cls.request_cancel.assert_called_once_with("run-001")

    async def test_cancel_completed_fails(self):
        """已完成的工作流不能取消。"""
        service = WorkflowService()
        with mock_workflow_session() as session:
            mock_run = MagicMock()
            mock_run.status = "completed"
            session.query.return_value.filter.return_value.first.return_value = mock_run

            result = await service.cancel_workflow_run("user-001", "run-001")

        assert result["code"] == 1

    async def test_cancel_not_found(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            session.query.return_value.filter.return_value.first.return_value = None

            result = await service.cancel_workflow_run("user-001", "nonexistent")

        assert result["code"] == 1
        assert result["message"] == "运行记录不存在"


# ── get_run_status ───────────────────────────────────────────────────────────


class TestGetRunStatus:
    """获取运行状态测试"""

    async def test_get_status_found(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            mock_run = _make_orm({"id": "run-001", "status": "completed"})
            session.query.return_value.filter.return_value.first.return_value = mock_run
            session.query.return_value.filter.return_value.all.return_value = []

            result = await service.get_run_status("user-001", "run-001")

        assert result["code"] == 0
        assert result["data"]["id"] == "run-001"
        assert "node_outputs" in result["data"]

    async def test_get_status_not_found(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            session.query.return_value.filter.return_value.first.return_value = None

            result = await service.get_run_status("user-001", "nonexistent")

        assert result["code"] == 1


# ── get_run_status_simple ────────────────────────────────────────────────────


class TestGetRunStatusSimple:
    """轻量级运行状态查询测试"""

    async def test_found(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            mock_run = MagicMock()
            mock_run.id = "run-001"
            mock_run.status = "running"
            session.query.return_value.filter.return_value.first.return_value = mock_run

            result = await service.get_run_status_simple("run-001")

        assert result is not None
        assert result["id"] == "run-001"
        assert result["status"] == "running"

    async def test_not_found(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            session.query.return_value.filter.return_value.first.return_value = None

            result = await service.get_run_status_simple("nonexistent")

        assert result is None


# ── list_workflow_runs ───────────────────────────────────────────────────────


class TestListWorkflowRuns:
    """列出运行记录测试"""

    async def test_list_runs(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            mock_query = MagicMock()
            session.query.return_value = mock_query
            mock_query.filter.return_value.order_by.return_value.count.return_value = 3
            mock_query.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [
                _make_orm({"id": "run-001"}),
                _make_orm({"id": "run-002"}),
            ]

            result = await service.list_workflow_runs("user-001", "wf-001")

        assert result["code"] == 0
        assert result["data"]["total"] == 3
        assert len(result["data"]["items"]) == 2


# ── list_workflow_logs ───────────────────────────────────────────────────────


class TestListWorkflowLogs:
    """列出工作流日志测试"""

    async def test_logs_found(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            mock_run = MagicMock()
            session.query.return_value.filter.return_value.first.return_value = mock_run
            MagicMock()
            # Second query call for logs
            session.query.return_value.filter.return_value.order_by.return_value.count.return_value = 2
            session.query.return_value.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [
                _make_orm({"level": "INFO"})
            ]

            result = await service.list_workflow_logs("user-001", "run-001")

        assert result["code"] == 0

    async def test_logs_run_not_found(self):
        service = WorkflowService()
        with mock_workflow_session() as session:
            session.query.return_value.filter.return_value.first.return_value = None

            result = await service.list_workflow_logs("user-001", "nonexistent")

        assert result["code"] == 1
        assert result["message"] == "run not found"


# ── list_registered_nodes ────────────────────────────────────────────────────


class TestListRegisteredNodes:
    """列出已注册节点测试"""

    async def test_list_nodes(self):
        service = WorkflowService()
        with (
            patch("backend.src.apps.workflow.infrastructure.workflow_service.load_all_nodes"),
            patch(
                "backend.src.apps.workflow.infrastructure.workflow_service.ALL_WORK_NODES",
                {},
            ),
        ):
            result = await service.list_registered_nodes()

        assert result["code"] == 0
        assert isinstance(result["data"], list)


# ── get_node_schema ──────────────────────────────────────────────────────────


class TestGetNodeSchema:
    """获取节点 schema 测试"""

    async def test_node_not_found(self):
        service = WorkflowService()
        with (
            patch("backend.src.apps.workflow.infrastructure.workflow_service.load_all_nodes"),
            patch(
                "backend.src.apps.workflow.infrastructure.workflow_service.ALL_WORK_NODES",
                {},
            ),
        ):
            result = await service.get_node_schema("NonExistentNode")

        assert result["code"] == 1
        assert "not found" in result["message"]
