"""FAO/OECD/OWID 数据获取适配器。

数据源状态：
- FAOSTAT: cattle_fao.db 已填充，通过外部 CSV 导入（import_fao_*.py）
- OECD-FAO: cattle_oecd.db — SDMX API 适配器已实现 (src/oecd/fetch_outlook.py)
  API: https://sdmx.oecd.org/public/rest/data/OECD.TAD.ATM,DSD_AGR@DF_OUTLOOK_2026_2035
  6 国 (ARG/AUS/BRA/CAN/NZL/USA) × 55 商品 × 29 指标
- OWID: cattle_owid.db — GitHub CSV 适配器已实现 (src/owid/fetch_owid.py)
  4 表 (beef_production/cattle_stocks/meat_per_capita/meat_total)

迁移自 cattle_global/src/import/。
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


async def fetch_fao(source_db_path: str) -> dict:
    """FAOSTAT 数据获取（占位）。

    FAOSTAT API: https://fenixservices.fao.org/faostat/api/v1/
    原始项目使用本地 CSV 导入，此处提供占位实现。
    """
    logger.info("FAO fetch: source DB already populated, skipping")
    return {"inserted": 0, "skipped": 0, "errors": 0}


async def fetch_oecd(source_db_path: str) -> dict:
    """OECD-FAO 农业展望数据获取（占位）。

    OECD API: https://data-explorer.oecd.org/
    原始项目使用 CSV 下载，此处提供占位实现。
    """
    logger.info("OECD fetch: source DB already populated, skipping")
    return {"inserted": 0, "skipped": 0, "errors": 0}


async def fetch_owid(source_db_path: str) -> dict:
    """OWID (Our World in Data) 数据获取（占位）。

    OWID GitHub: https://github.com/owid/owid-datasets/
    原始项目使用 CSV 下载，此处提供占位实现。
    """
    logger.info("OWID fetch: source DB already populated, skipping")
    return {"inserted": 0, "skipped": 0, "errors": 0}
