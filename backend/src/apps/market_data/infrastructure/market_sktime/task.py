"""
market_sktime/task.py - 任务管理服务
=========================================
提供任务状态管理功能。
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from backend.src.apps.market_data.infrastructure.market_sktime.registry import TASK_REGISTRY

logger = logging.getLogger(__name__)


class SktimeTaskService:
    """任务管理服务"""

    def __init__(self, result_service) -> None:
        self._result = result_service

    def get_task(self, task_id: str) -> dict[str, Any]:
        """获取任务状态"""
        task = TASK_REGISTRY.get(task_id)
        if not task:
            raise ValueError("任务不存在")
        return task

    def set_task_state(
        self,
        task_id: str,
        *,
        status: str,
        progress: int,
        result: dict[str, Any] | None = None,
        error: dict[str, Any] | None = None,
    ) -> None:
        """更新任务状态"""
        task = TASK_REGISTRY.get(task_id)
        if not task:
            return
        task.update(
            {
                "status": status,
                "progress": progress,
                "updated_at": datetime.utcnow().isoformat(),
                "result": result,
                "error": error,
            }
        )
        # 注意：这里需要访问 repository，可能需要延迟导入或依赖注入
        # self.repository.upsert('market_sktime_tasks', task)
