"""FBX 采集器 —— Freightos Baltic Index（波罗的海货运指数）。

数据源：Freightos Baltic Index (FBX)
网址：https://terminal.freightos.com/ 或 https://fbx.freightos.com/

采集美西→中国和美东→中国两条核心航线。
注意：Freightos Terminal 免费版可能要求注册/API Key，
如无法访问则记录警告并返回空列表。

HTTP 请求与数据解析逻辑已提取至 infrastructure/adapters/fbx_adapter.py。
"""

from __future__ import annotations

import logging

from backend.src.apps.shipping.domain.value_objects import DataSource
from backend.src.apps.shipping.infrastructure.adapters.fbx_adapter import FbxAdapter
from backend.src.apps.shipping.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 航线定义
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_FBX_ROUTES: list[dict] = [
    {
        "route_code": "FBX02",
        "route_name": "美西→中国（FBX02）",
        "origin_region": "North_America_West",
        "origin_countries": ["United_States"],
        "destination": "China",
        "unit": "usd_per_feu",
    },
    {
        "route_code": "FBX04",
        "route_name": "美东→中国（FBX04）",
        "origin_region": "North_America_East",
        "origin_countries": ["United_States", "Canada"],
        "destination": "China",
        "unit": "usd_per_feu",
    },
]


class FbxCollector(BaseCollector):
    """FBX（Freightos Baltic Index）采集器。

    从 Freightos 网站采集全球集装箱运价指数，
    核心关注美西→中国和美东→中国两条航线。
    数据单位为 USD/FEU。

    HTTP 请求与数据解析委托给 FbxAdapter，
    采集器本身只关注航线定义与接口协议。
    """

    source: DataSource = DataSource.FBX

    def get_routes(self) -> list[dict]:
        """返回 FBX 数据源覆盖的航线定义。"""
        return _FBX_ROUTES

    async def fetch(self) -> list[dict]:
        """采集 FBX 运价数据。

        委托 FbxAdapter 执行 HTTP 请求与数据解析。

        Returns:
            采集到的运价数据列表
        """
        logger.info("[FBX] 开始采集运价数据...")
        adapter = FbxAdapter(
            max_retries=self._max_retries,
            retry_delay=self._retry_delay,
            timeout=self._timeout,
        )
        records = await adapter.fetch()
        logger.info("[FBX] 采集完成，共 %d 条记录", len(records))
        return records
