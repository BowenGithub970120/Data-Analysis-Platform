"""Comtrade 数据采集器。

数据来源：UN Comtrade 国际贸易数据库。
采集方式：API 调用 → 解析 → 写入 cattle_global.db。

基类 BaseCollector 提供默认 collect() 和 _collect_table() 实现，
子类只需声明 source_name、source_type、_TABLES 即可。
"""

from __future__ import annotations

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector


class ComtradeCollector(BaseCollector):
    """UN Comtrade 贸易数据采集器。

    采集全球牛肉及相关产品的进出口贸易数据。
    HS 编码：0201（鲜/冷藏牛肉）、0202（冻牛肉）、
           0206（牛杂碎）、160250（牛肉制品）。
    """

    source_name: str = "comtrade"
    source_type: DataSourceType = DataSourceType.API

    _TABLES: list[str] = [
        "comtrade_trade",
    ]
