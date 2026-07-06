"""Australia 数据采集器。

数据来源：MLA (Meat & Livestock Australia) / ABS 公开数据。
采集方式：CSV 下载 → 解析 → 写入 cattle_global.db。

基类 BaseCollector 提供默认 collect() 和 _collect_table() 实现，
子类只需声明 source_name、source_type、_TABLES 即可。
"""

from __future__ import annotations

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector


class AustraliaCollector(BaseCollector):
    """澳大利亚牛肉产业数据采集器。

    采集 MLA 屠宰量、存栏量、出口数据，
    以及 ABS 农业统计等。
    """

    source_name: str = "australia"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD

    _TABLES: list[str] = [
        "aus_export_price_idx",
        "aus_meat_prod_v2",
        "aus_slaughter_v2",
    ]
