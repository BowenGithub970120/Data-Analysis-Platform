"""WorkflowService 单元测试"""

from unittest.mock import MagicMock, patch

import pytest

from backend.src.apps.workflow.infrastructure.workflow_service import WorkflowService


@pytest.fixture
def svc():
    return WorkflowService()


class TestWorkflowServiceCRUD:
    @pytest.mark.asyncio
    async def test_create_workflow(self, svc):
        payload = {"name": "test-workflow", "description": "desc", "graph_json": "{}"}
        with patch("backend.src.apps.workflow.infrastructure.workflow_service.get_sync_session") as mock_session:
            mock_db = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=mock_db)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)
            mock_db.add = MagicMock()
            mock_db.flush = MagicMock()
            # Mock the ORM object after flush (it gets an id)
            mock_db.add.side_effect = lambda orm: setattr(orm, "id", "wf-123")
            result = await svc.create_workflow("user-1", payload)  # noqa: F841
            assert mock_db.add.called

    @pytest.mark.asyncio
    async def test_list_workflows(self, svc):
        with patch("backend.src.apps.workflow.infrastructure.workflow_service.get_sync_session") as mock_session:
            mock_db = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=mock_db)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)
            mock_db.query.return_value.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = []
            mock_db.query.return_value.filter.return_value.count.return_value = 0
            result = await svc.list_workflows("user-1", limit=10, offset=0)
            assert isinstance(result, dict)


class TestConcurrencyControl:
    def test_max_per_user_constant(self):
        from backend.src.apps.workflow.infrastructure.workflow_service import _MAX_PER_USER

        assert _MAX_PER_USER == 2
