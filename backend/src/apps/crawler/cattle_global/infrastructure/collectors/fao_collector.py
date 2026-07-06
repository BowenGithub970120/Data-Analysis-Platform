"""FAO 数据采集器。

数据来源：FAOSTAT 公开数据库。
采集方式：CSV 下载 → 解析 → 写入 cattle_global.db。

基类 BaseCollector 提供默认 collect() 和 _collect_table() 实现，
子类只需声明 source_name、source_type、_TABLES 即可。
"""

from __future__ import annotations

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector


class FAOCollector(BaseCollector):
    """FAO 全球农业数据采集器。

    采集 FAOSTAT 畜牧业生产、贸易、价格、粮食平衡表等数据。
    """

    source_name: str = "fao"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD

    _TABLES: list[str] = [
        "fao_prices",
        "fao_production_crops_livestock",
        "fao_production_crops_livestock_e_areacodes",
        "fao_production_crops_livestock_e_elements",
        "fao_production_crops_livestock_e_flags",
        "fao_production_crops_livestock_e_itemcodes",
        "fao_value_of_production",
    ]
