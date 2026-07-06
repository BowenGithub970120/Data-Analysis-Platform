"""Brazil 数据采集器。

数据来源：巴西 IBGE / COMEX STAT / CEPEA 公开数据。
采集方式：CSV 下载 → 解析 → 写入 cattle_global.db。

基类 BaseCollector 提供默认 collect() 和 _collect_table() 实现，
子类只需声明 source_name、source_type、_TABLES 即可。
"""

from __future__ import annotations

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector


class BrazilCollector(BaseCollector):
    """巴西牛肉产业数据采集器。

    采集 IBGE 屠宰量、存栏量、CEPEA 价格指数、
    COMEX STAT 出口数据等。
    """

    source_name: str = "brazil"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD

    _TABLES: list[str] = [
        "b3_bgi_futures",
        "cepea_meta",
        "cepea_precos",
        "ibge_slaughter_monthly",
        "ibge_slaughter_quarterly",
        "ibge_slaughter_state",
        "ipea_abate12_abpebo12",
        "ipea_abate12_abpebv12",
        "ipea_abate12_abpeno12",
        "ipea_abate12_abpeva12",
        "ipea_abate12_abqubo12",
        "ipea_abate12_abqubv12",
        "ipea_abate12_abquno12",
        "ipea_abate12_abquva12",
        "ipea_deral12_prbgo12",
        "ipea_ifs12_beefb12",
    ]
