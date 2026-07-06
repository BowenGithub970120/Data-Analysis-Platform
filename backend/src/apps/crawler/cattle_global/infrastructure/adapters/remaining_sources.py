"""FAO/OECD/OWID 数据获取适配器（占位 → 可扩展）。

这些数据源当前通过外部手动下载维护源 DB，
此处提供基础占位实现，待后续补充具体 API 逻辑。

数据源：
- FAOSTAT: db/cattle_fao.db — FAO 农业统计
- OECD-FAO: db/cattle_oecd.db — 农业展望 CSV
- OWID: db/cattle_owid.db — Our World in Data CSVs

迁移自 cattle_global/src/import/import_fao_*.py + import_oecd.py。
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
