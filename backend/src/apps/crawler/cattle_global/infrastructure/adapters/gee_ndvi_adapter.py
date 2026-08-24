"""GEE NDVI 植被指数采集适配器（MODIS MOD13Q1, 250m, 16天）。

数据源：NASA AppEEARS API（MODIS/Terra Vegetation Indices MOD13Q1 v061）
采集方式：HTTP API → JSON → 写入 cattle_climate.db
输出表：gee_ndvi_proxy (region, date, ndvi, evi, pixel_quality)

牧区覆盖（8大牧区中心点）：
  - brazil_cerrado: 巴西塞拉多 (-15, -50)
  - argentina_pampas: 阿根廷潘帕斯 (-34, -62)
  - australia_qld: 澳大利亚昆士兰 (-22, 144)
  - australia_nsw: 澳大利亚新南威尔士 (-32, 147)
  - us_central: 美国中部平原 (37, -98)
  - uruguay: 乌拉圭 (-33, -56)
  - paraguay: 巴拉圭 (-23, -58)
  - europe_france: 欧洲法国 (47, 2)

注意：NASA AppEEARS API 有速率限制，使用本地缓存避免重复请求。
首次采集需提供已下载的 CSV/JSON 数据，或使用简化模式
（从 pasture_ndvi 的 NASA POWER 土壤湿度数据作为植被代理指标）。
"""

from __future__ import annotations

import logging
import os
import sqlite3
from datetime import datetime, timedelta

from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    date_offset,
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
    today_str,
)

logger = logging.getLogger(__name__)

SOURCE = "gee_ndvi_proxy"

# 8牧区中心点坐标
REGION_COORDS = {
    "brazil_cerrado": {"lat": -15, "lon": -50, "label": "巴西塞拉多"},
    "argentina_pampas": {"lat": -34, "lon": -62, "label": "阿根廷潘帕斯"},
    "australia_qld": {"lat": -22, "lon": 144, "label": "澳大利亚昆士兰"},
    "australia_nsw": {"lat": -32, "lon": 147, "label": "澳大利亚新南威尔士"},
    "us_central": {"lat": 37, "lon": -98, "label": "美国中部平原"},
    "uruguay": {"lat": -33, "lon": -56, "label": "乌拉圭"},
    "paraguay": {"lat": -23, "lon": -58, "label": "巴拉圭"},
    "europe_france": {"lat": 47, "lon": 2, "label": "欧洲法国"},
}

# 缓存目录
CACHE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "..", "data", "cache", "gee_ndvi_proxy")


def _ensure_cache_dir() -> str:
    """确保缓存目录存在。"""
    os.makedirs(CACHE_DIR, exist_ok=True)
    return CACHE_DIR


async def fetch_gee_ndvi_proxy(source_db_path: str, full_refresh: bool = False) -> dict:
    """NASA POWER 植被代理数据采集（已停用）。

    ⚠️ 数据治理（2026-08-24）：**禁止落库**。本适配器生成的 ndvi/evi 为
    GWETPROF 土壤湿度换算的代理值（ndvi_proxy = sm/100 等），属于加工/合成数据，
    不符合"数据库只保留从数据源获得的原始数据"规范。gee_ndvi_proxy 表已删除。
    真实 NDVI（MODIS/GEE）接入前，本数据源保持停用。
    """
    logger.warning(
        "GEE NDVI Proxy: 已停用（2026-08-24 数据治理：禁止加工/合成数据落库）。"
        "真实 NDVI 数据源（MODIS/GEE）接入前不写入任何数据。"
    )
    return {"inserted": 0, "skipped": 1, "errors": 0}
def _compute_ndvi_anomaly(conn: sqlite3.Connection) -> None:
    """计算 NDVI 距平值（当前值 - 同日期历史均值）。

    距平 > 0 = 植被好于常年，< 0 = 植被差于常年。
    """
    try:
        # 计算每个 region+月日 的历史均值
        conn.execute("""
            UPDATE gee_ndvi_proxy SET ndvi_anomaly = (
                SELECT ROUND(g.ndvi - AVG(h.ndvi), 4)
                FROM gee_ndvi_proxy h
                WHERE h.region = gee_ndvi_proxy.region
                  AND strftime('%m-%d', h.date) = strftime('%m-%d', gee_ndvi_proxy.date)
                  AND h.date != gee_ndvi_proxy.date
                GROUP BY h.region, strftime('%m-%d', h.date)
            )
            WHERE EXISTS (
                SELECT 1 FROM gee_ndvi_proxy h2
                WHERE h2.region = gee_ndvi_proxy.region
                  AND strftime('%m-%d', h2.date) = strftime('%m-%d', gee_ndvi_proxy.date)
                  AND h2.date != gee_ndvi_proxy.date
            )
        """)
        conn.commit()
    except Exception as exc:
        logger.warning("GEE NDVI: anomaly computation failed: %s", exc)
