"""Europe 数据采集器。

数据来源：Eurostat / EU Commission 公开数据。
采集方式：CSV 下载 → 解析 → 写入 cattle_global.db。

基类 BaseCollector 提供默认 collect() 和 _collect_table() 实现，
子类只需声明 source_name、source_type、_TABLES 即可。
"""

from __future__ import annotations

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector


class EuropeCollector(BaseCollector):
    """欧洲牛肉产业数据采集器。

    采集 Eurostat 屠宰量、存栏量、进出口、价格数据等。
    """

    source_name: str = "europe"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD

    _TABLES: list[str] = [
        "euro_animal_dim",
        "euro_cattle_herds",
        "euro_dairy_dim",
        "euro_fatprot",
        "euro_geo_dim",
        "euro_meat_dim",
        "euro_meat_prod",
        "euro_milk",
        "euro_milk_price",
        "euro_pig_herds",
        "euro_slaughter",
    ]
