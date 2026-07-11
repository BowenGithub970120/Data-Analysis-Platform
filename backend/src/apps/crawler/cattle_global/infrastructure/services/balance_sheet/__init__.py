"""供需平衡表服务包(2026-07-11 新增)

将原 C:\\Users\\Scarcity\\Desktop\\beef_balance_sheet\\ 双层平衡表逻辑
内化到主项目,数据源从 Simulated 改为 USDA FAS PS&D 真实 API。

模块结构:
    models.py         BalanceSheetRecord / Country / DataSource
    calculator.py     filter / aggregate / derive_indicators / validate / yoy
    data_source.py    PS&D API → BalanceSheetRecord 转换
"""

from backend.src.apps.crawler.cattle_global.infrastructure.services.balance_sheet.calculator import (
    aggregate_by_country,
    aggregate_by_year,
    compute_yoy,
    derive_indicators,
    filter_records,
    global_summary,
    validate_balance,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.balance_sheet.data_source import (
    build_balance_sheet_from_psd,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.balance_sheet.models import (
    COUNTRY_TO_ISO,
    ISO_TO_COUNTRY,
    BalanceSheet,
    BalanceSheetRecord,
    Country,
    DataSource,
)

__all__ = [
    "BalanceSheet",
    "BalanceSheetRecord",
    "Country",
    "DataSource",
    "ISO_TO_COUNTRY",
    "COUNTRY_TO_ISO",
    "filter_records",
    "aggregate_by_country",
    "aggregate_by_year",
    "global_summary",
    "derive_indicators",
    "validate_balance",
    "compute_yoy",
    "build_balance_sheet_from_psd",
]
