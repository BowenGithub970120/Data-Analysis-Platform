"""ExperimentService 单元测试"""

from unittest.mock import MagicMock, patch

import pytest

from backend.src.apps.backtest.infrastructure.experiment_service import ExperimentService


@pytest.fixture
def svc():
    return ExperimentService()


class TestExperimentService:
    def test_init(self, svc):
        assert svc is not None

    @pytest.mark.asyncio
    async def test_run_ai_pipeline_streaming_exists(self, svc):
        """验证 run_ai_pipeline_streaming 方法存在"""
        assert hasattr(svc, "run_ai_pipeline_streaming")

    async def test_list_experiments(self, svc):
        with patch("backend.src.apps.backtest.infrastructure.experiment_service.get_sync_session") as mock_session:
            mock_db = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=mock_db)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)
            mock_db.query.return_value.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = []
            mock_db.query.return_value.filter.return_value.count.return_value = 0
            result = await svc.list_experiments("user-1", limit=10, offset=0)
            assert isinstance(result, dict)
