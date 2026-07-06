"""Argentina 数据采集器。

数据来源：阿根廷农业部（MAGyP / SENASA）公开数据。
采集方式：CSV 下载 → 解析 → 写入 cattle_global.db。

基类 BaseCollector 提供默认 collect() 和 _collect_table() 实现，
子类只需声明 source_name、source_type、_TABLES 即可。
"""

from __future__ import annotations

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector


class ArgentinaCollector(BaseCollector):
    """阿根廷牛肉产业数据采集器。

    采集 SENASA 屠宰量、存栏量、出口等数据，
    以及 MAGyP 市场价格数据。
    """

    source_name: str = "argentina"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD

    _TABLES: list[str] = [
        "ipcva_avg_weights",
        "ipcva_consumer_prices",
        "ipcva_consumption",
        "ipcva_precios_gancho",
        "ipcva_precios_pie",
        "ipcva_production",
        "magyp_beef_prod_kt",
        "magyp_cattle_indicators",
        "magyp_cattle_price",
        "magyp_cattle_slaughter",
        "magyp_faena_total",
        "magyp_industry_indicators",
        "magyp_international_price",
        "magyp_leche_cruda",
        "magyp_meat_export_kt",
        "magyp_mercosur_price",
        "magyp_monthly_summary",
        "magyp_novillos_precio",
        "magyp_slaughter_khs",
        "magyp_steer_price",
        "senasa_carne_pais",
        "senasa_carne_rubro_mes",
        "senasa_crns_operaci_n_por_especie",
        "senasa_crns_pais_por_operaci_n",
        "senasa_lacteos_pais",
    ]
