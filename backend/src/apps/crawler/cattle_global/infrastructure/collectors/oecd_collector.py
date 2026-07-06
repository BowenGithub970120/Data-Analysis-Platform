"""OECD 数据采集器。

数据来源：OECD Agriculture Statistics 公开数据。
采集方式：CSV 下载 → 解析 → 写入 cattle_global.db。

基类 BaseCollector 提供默认 collect() 和 _collect_table() 实现，
子类只需声明 source_name、source_type、_TABLES 即可。
"""

from __future__ import annotations

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector


class OECDCollector(BaseCollector):
    """OECD 农业统计采集器。

    采集 OECD-FAO Agricultural Outlook 中的牛肉产量、
    消费、价格、贸易等预测和统计数据。
    """

    source_name: str = "oecd"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD

    _TABLES: list[str] = [
        "oecd_ARG",
        "oecd_AUS",
        "oecd_BRA",
        "oecd_CAN",
        "oecd_NZL",
        "oecd_USA",
    ]
