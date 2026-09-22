"""仪表盘领域 —— 仓储端口（Port）。

仪表盘为聚合查询边界，各业务域数据由 ``application`` 层通过领域服务编排获取，
本身不持有独立仓储实现。此处声明端口接口，供 application 编排层依赖注入测试与组装。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class DashboardDataStore(ABC):
    """仪表盘聚合数据端口。

    具体聚合逻辑见 application/query_handlers.py（依赖各业务域服务），
    该端口用于当聚合源需解耦为可替换适配器时定义统一取数接口。
    """

    @abstractmethod
    def fetch_overview(self, user_id: str, **kwargs: Any) -> dict[str, Any]:
        """按用户汇总仪表盘概览数据。"""
        raise NotImplementedError
