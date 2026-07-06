"""Uruguay 数据采集器。

数据来源：INAC / MGAP 公开数据。
采集方式：CSV 下载 → 解析 → 写入 cattle_global.db。

基类 BaseCollector 提供默认 collect() 和 _collect_table() 实现，
子类只需声明 source_name、source_type、_TABLES 即可。
"""

from __future__ import annotations

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector


class UruguayCollector(BaseCollector):
    """乌拉圭牛肉产业数据采集器。

    采集 INAC 屠宰量、价格、出口数据等。
    """

    source_name: str = "uruguay"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD

    _TABLES: list[str] = [
        "inac_annual_slaughter_faenaxdpto_1991_al_2000",
        "inac_annual_slaughter_faenaxdpto_2001",
        "inac_annual_slaughter_faenaxdpto_2002_en_adelante",
        "inac_annual_slaughter_tabla_din_mica_1",
        "inac_annual_slaughter_tabla_din_mica_2",
        "inac_exportacion_destino",
        "inac_exportacion_evolucion",
        "inac_exportacion_exportador",
        "inac_exportacion_mercados",
        "inac_exportacion_producto",
        "inac_faena_bovinos_mensual",
        "inac_faena_edad",
        "inac_faena_especie",
        "inac_faena_establecimiento",
        "inac_faena_establecimiento_mes",
        "inac_faena_peso_categoria",
        "inac_faena_peso_especie",
        "inac_monthly_slaughter_serie_faena",
        "inac_monthly_slaughter_tabla_din_mica_1",
        "inac_monthly_slaughter_tabla_din_mica_2",
        "inac_monthly_weights_bovinos",
        "inac_monthly_weights_tabla_din_mica",
        "inac_precios",
        "inac_precios_meta",
        "inac_weekly_dressing_dcp3_bdd",
        "inac_weekly_dressing_grafico",
        "inac_weekly_slaughter_bovinos",
        "inac_weekly_slaughter_ovinos",
    ]
