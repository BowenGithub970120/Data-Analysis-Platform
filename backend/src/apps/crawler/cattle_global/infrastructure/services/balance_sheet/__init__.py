"""供需平衡表服务包(2026-07-11 新增)

将原 C:\\Users\\Scarcity\\Desktop\\beef_balance_sheet\\ 双层平衡表逻辑
内化到主项目,数据源从 Simulated 改为 USDA FAS PS&D 真实 API。

2026-07-11 重构:
  - 数据流改为 独立 SQLite DB (global_psd.db)  ←  UsdaPsdPuller  →  服务层
  - 后端只保存 + 返回原始数据
  - 派生指标(自给率/进口依存/出口占比/库存消费比) + YoY + 校验由前端实时计算

模块结构:
    models.py         BalanceSheetRecord / Country / DataSource
    calculator.py     filter / aggregate / derive_indicators / validate / yoy (保留兼容)
    data_source.py    DB → BeefBalanceRecord 转换(只读 raw,不算派生)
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
    BeefBalanceRecord,
    build_balance_sheet_from_psd,
    build_raw_balance_sheet_from_db,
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
    "BeefBalanceRecord",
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
    "build_raw_balance_sheet_from_db",
]
