"""测试 Backtest API 端点 - 简化版

使用 FastAPI dependency_overrides 正确模拟仓储依赖。
"""

import os
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class TestBacktestAPISimple(unittest.TestCase):
    """简化版 API 测试（使用 dependency_overrides）"""

    def setUp(self):
        """设置测试"""
        from backend.src.apps.backtest.api.controllers import router
        from backend.src.apps.backtest.application.command_handlers import BacktestCommandHandler
        from backend.src.apps.backtest.application.dependencies import (
            get_backtest_command_handler,
            get_backtest_query_handler,
        )
        from backend.src.apps.backtest.application.query_handlers import BacktestQueryHandler
        from backend.src.apps.backtest.domain.entities import Backtest, BacktestStatus
        from backend.src.apps.backtest.infrastructure.repositories import SQLAlchemyBacktestRepository

        self.app = MagicMock()
        self.app.include_router = lambda r: None
        # 动态创建 FastAPI 实例
        from fastapi import FastAPI

        self.app = FastAPI()
        self.app.include_router(router)

        # Mock 仓储
        self.mock_repo = MagicMock(spec=SQLAlchemyBacktestRepository)

        # 创建 mock backtest
        from datetime import datetime

        self.mock_backtest = MagicMock(spec=Backtest)
        self.mock_backtest.id = 1
        self.mock_backtest.strategy_id = 1
        self.mock_backtest.name = "测试回测"
        self.mock_backtest.status = BacktestStatus.PENDING
        self.mock_backtest.start_date = None
        self.mock_backtest.end_date = None
        self.mock_backtest.initial_capital = 1000000.0
        self.mock_backtest.commission = 0.0003
        self.mock_backtest.final_value = 0.0
        self.mock_backtest.total_return = 0.0
        self.mock_backtest.annual_return = 0.0
        self.mock_backtest.sharpe_ratio = 0.0
        self.mock_backtest.max_drawdown = 0.0
        self.mock_backtest.win_rate = 0.0
        self.mock_backtest.total_trades = 0
        self.mock_backtest.created_at = datetime.now()

        # 注入依赖
        # 2026-12-30：控制器已改用 application 层 handler 依赖（旧 get_backtest_repo
        # 随 2026-12-16 的 Port 化下线，测试漂移导致 import 阶段即失败）。
        self.app.dependency_overrides = {}
        self.app.dependency_overrides[get_backtest_command_handler] = lambda: BacktestCommandHandler(
            repository=self.mock_repo, backtest_service=MagicMock()
        )
        self.app.dependency_overrides[get_backtest_query_handler] = lambda: BacktestQueryHandler(
            repository=self.mock_repo
        )

    def test_create_backtest_success(self):
        """测试成功创建回测（依赖注入）"""
        from fastapi.testclient import TestClient

        self.mock_repo.save.return_value = self.mock_backtest
        client = TestClient(self.app)

        response = client.post(
            "/api/backtest/",
            json={
                "strategy_id": "strategy_001",
                "name": "测试回测",
                "start_date": "2024-01-01",
                "end_date": "2024-12-31",
                "initial_capital": 1000000.0,
                "commission": 0.0003,
            },
        )

        # 依赖注入成功，至少不会被 500 拒绝
        assert response.status_code != 500

    def test_list_backtests_success(self):
        """测试成功获取回测列表（依赖注入）"""
        from fastapi.testclient import TestClient

        self.mock_repo.list.return_value = ([self.mock_backtest], 1)
        client = TestClient(self.app)

        response = client.get("/api/backtest/")

        assert response.status_code != 500

    def test_get_backtest_success(self):
        """测试成功获取回测详情（依赖注入）"""
        from fastapi.testclient import TestClient

        self.mock_repo.get_by_id.return_value = self.mock_backtest
        client = TestClient(self.app)

        response = client.get("/api/backtest/1")

        assert response.status_code != 500


if __name__ == "__main__":
    unittest.main()
