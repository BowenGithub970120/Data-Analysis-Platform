"""
market_sktime_data.py - 数据获取服务
====================================
提供市场数据、项目数据获取和预览功能。
"""

from __future__ import annotations

import logging
from typing import Any

from backend.src.apps.market_data.infrastructure.market_data_adapter import (
    get_market_series,
    get_project_series,
    preview_project_series,
    test_project_source,
)

logger = logging.getLogger(__name__)


class SktimeDataService:
    """数据获取服务"""

    def get_market_data(
        self,
        source: str,
        symbol: str,
        start_date: str,
        end_date: str,
        frequency: str,
    ) -> dict[str, Any]:
        """获取市场数据"""
        return get_market_series(source, symbol, start_date, end_date, frequency)

    def get_project_series(
        self,
        source_key: str,
        field: str,
        exogenous_fields: list[str] | None,
        symbol: str | None,
        start_date: str | None,
        end_date: str | None,
        frequency: str,
    ) -> dict[str, Any]:
        """获取项目数据序列"""
        return get_project_series(source_key, field, exogenous_fields, symbol, start_date, end_date, frequency)

    def preview_project_series(
        self,
        source_key: str,
        field: str,
        exogenous_fields: list[str] | None,
        symbol: str | None,
        start_date: str | None,
        end_date: str | None,
        frequency: str,
    ) -> dict[str, Any]:
        """预览项目数据序列（前几条）"""
        return preview_project_series(source_key, field, exogenous_fields, symbol, start_date, end_date, frequency)

    def test_project_source(self, source_key: str, symbol: str | None) -> dict[str, Any]:
        """测试项目数据源连接"""
        return test_project_source(source_key, symbol)
