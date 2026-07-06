"""MLA 数据采集器。

数据来源：Meat & Livestock Australia 公开数据。
采集方式：CSV 下载 → 解析 → 写入 cattle_global.db。

基类 BaseCollector 提供默认 collect() 和 _collect_table() 实现，
子类只需声明 source_name、source_type、_TABLES 即可。
"""

from __future__ import annotations

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector


class MLACollector(BaseCollector):
    """MLA 澳洲肉类畜牧数据采集器。

    采集 MLA 行业指标、价格报告、出口统计等详细数据。
    """

    source_name: str = "mla"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD

    _TABLES: list[str] = [
        "mla_indicators",
        "mla_report10_nlrs_slaughter",
        "mla_report1_exports",
        "mla_report2_herd",
        "mla_report3_slaughter_prod",
        "mla_report4_yardings",
        "mla_report5_indicators_by_indicator",
        "mla_report6_indicators_by_saleyard",
        "mla_report7_global_cattle",
        "mla_report8_us_domestic",
        "mla_report9_us_import",
        "mla_reports_index",
        "mla_saleyards",
    ]
