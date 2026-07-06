"""OWID 数据采集器。

数据来源：Our World in Data 公开数据集。
采集方式：CSV 下载 → 解析 → 写入 cattle_global.db。

基类 BaseCollector 提供默认 collect() 和 _collect_table() 实现，
子类只需声明 source_name、source_type、_TABLES 即可。
"""

from __future__ import annotations

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector


class OWIDCollector(BaseCollector):
    """OWID 全球数据采集器。

    采集 Our World in Data 的全球肉类消费、
    人均蛋白质摄入、土地使用、温室气体排放等数据。
    """

    source_name: str = "owid"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD

    _TABLES: list[str] = [
        "owid_beef_production",
        "owid_cattle_stocks",
        "owid_meat_per_capita",
        "owid_meat_total",
    ]
