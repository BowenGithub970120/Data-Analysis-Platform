"""IMF World Economic Outlook (WEO) 数据下载适配器。

数据来源：IMF WEO API
- Base URL: https://www.imf.org/external/datamapper/api/v1/
- 无需认证，公开访问
- 返回 JSON 格式

关注指标（牛肉产业链宏观驱动）：
- NGDPD: GDP (current prices, USD)
- NGDP_RPCH: GDP growth (real, %)
- PCPI: CPI inflation (avg, %)
- LP: Population (persons)
- NGSD_NGDP: Gross national savings (% of GDP)

覆盖国家（主要牛肉贸易国）：
- USA, BRA, ARG, AUS, CAN, CHN, EU, JPN, KOR, MEX, IND, ZAF, NZL, URY, PRY

写入 cattle_global.db 的 imf_weo 表。
"""

from __future__ import annotations

import logging
import os as _os
import sqlite3
from pathlib import Path
from typing import Any

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    request_fallback,
)
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_year,
    record_fetch_meta,
    should_skip_api_call,
    today_str,
)

logger = logging.getLogger(__name__)

# ━━━ 配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

IMF_WEO_BASE_URL: str = "https://www.imf.org/external/datamapper/api/v1"

# WEO 指标代码 → 显示名称
IMF_INDICATORS: dict[str, str] = {
    "NGDPD": "GDP (current USD, billions)",
    "NGDP_RPCH": "Real GDP Growth (%)",
    "PCPI": "Inflation (avg CPI, %)",
    "LP": "Population (millions)",
    "NGSD_NGDP": "Gross National Savings (% of GDP)",
}

# WEO 国家代码 → ISO3（主要牛肉贸易国）
IMF_COUNTRIES: dict[str, str] = {
    "USA": "United States",
    "BRA": "Brazil",
    "ARG": "Argentina",
    "AUS": "Australia",
    "CAN": "Canada",
    "CHN": "China",
    "EUU": "European Union",
    "JPN": "Japan",
    "KOR": "Korea",
    "MEX": "Mexico",
    "IND": "India",
    "ZAF": "South Africa",
    "NZL": "New Zealand",
    "URY": "Uruguay",
    "PRY": "Paraguay",
}

# ━━━ DDL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_IMF_WEO_DDL: str = """
CREATE TABLE IF NOT EXISTS imf_weo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    year INTEGER NOT NULL,
    country_code TEXT NOT NULL,
    country_name TEXT NOT NULL,
    indicator_code TEXT NOT NULL,
    indicator_name TEXT NOT NULL,
    value REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(year, country_code, indicator_code)
)
"""


# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_imf_weo(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 IMF WEO API 拉取宏观指标数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_global.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    db_path = Path(source_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    total_inserted: int = 0
    total_skipped: int = 0
    total_errors: int = 0

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    try:
        conn.execute(_IMF_WEO_DDL)
        conn.commit()

        # 增量检查：IMF WEO 每年更新 2 次（4月/10月），12小时内不重复获取
        if not full_refresh:
            try:
                last_year = get_last_year(conn, "imf_weo", "year")
                current_year = int(today_str()[:4])
                if last_year is not None and current_year <= last_year:
                    if should_skip_api_call(conn, "imf_weo", min_interval_hours=12):
                        logger.info(
                            "IMF WEO: skipped (last_year=%d, current_year=%d, fetched within 12h)",
                            last_year,
                            current_year,
                        )
                        return {"inserted": 0, "skipped": 1, "errors": 0}
            except Exception as exc:
                logger.debug("IMF WEO: incremental check failed (%s), falling back to full fetch", exc)

        # 获取代理配置
        from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

        _load_env()
        proxy_url: str | None = _os.environ.get("PROXY_HTTP") or _os.environ.get("HTTP_PROXY") or None

        timeout = aiohttp.ClientTimeout(total=60)
        # 审计 #23：IMF WEO 网关按 User-Agent 过滤——实测自定义短 UA
        # (cattle-global/1.0)、浏览器 UA、空 UA 一律 403 Access Denied；
        # HTTP 客户端默认 UA（Python/x aiohttp/x、curl/x）稳定 200。
        # 故不覆盖 UA，沿用 aiohttp 默认。
        headers: dict[str, str] = {
            "Accept": "application/json",
        }

        async with guarded_session(headers=headers, timeout=timeout) as session:
            for indicator_code, indicator_name in IMF_INDICATORS.items():
                # 构建国家代码列表（逗号分隔）
                country_codes = ",".join(IMF_COUNTRIES.keys())

                url = f"{IMF_WEO_BASE_URL}/{indicator_code}/{country_codes}"
                logger.info("IMF WEO: fetching %s (%s)", indicator_code, indicator_name)

                try:
                    async with request_fallback(session, "GET", url, proxy_url=proxy_url) as resp:
                        if resp.status != 200:
                            logger.warning("IMF WEO %s: HTTP %d", indicator_code, resp.status)
                            total_errors += 1
                            continue

                        data: dict[str, Any] = await resp.json()

                    inserted, skipped, errors = _parse_and_insert(
                        conn=conn,
                        data=data,
                        indicator_code=indicator_code,
                        indicator_name=indicator_name,
                    )
                    total_inserted += inserted
                    total_skipped += skipped
                    total_errors += errors
                    logger.info(
                        "IMF WEO %s: inserted=%d, skipped=%d, errors=%d",
                        indicator_code,
                        inserted,
                        skipped,
                        errors,
                    )

                except aiohttp.ClientError as exc:
                    logger.warning("IMF WEO %s: HTTP error: %s", indicator_code, exc)
                    total_errors += 1
                except Exception as exc:
                    logger.exception("IMF WEO %s: unexpected error: %s", indicator_code, exc)
                    total_errors += 1

        # 记录获取元数据
        try:
            last_year = get_last_year(conn, "imf_weo", "year")
            row_count = conn.execute("SELECT COUNT(*) FROM imf_weo").fetchone()[0]
            record_fetch_meta(
                conn,
                "imf_weo",
                last_date=str(last_year) if last_year is not None else None,
                row_count=row_count,
            )
        except Exception as exc:
            logger.debug("IMF WEO: record_fetch_meta failed: %s", exc)

    finally:
        conn.close()

    logger.info(
        "IMF WEO fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ 数据解析 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_and_insert(
    conn: sqlite3.Connection,
    data: dict[str, Any],
    indicator_code: str,
    indicator_name: str,
) -> tuple[int, int, int]:
    """解析 IMF WEO API 响应并写入 DB。

    IMF API 响应格式:
    {
      "values": {
        "NGDPD": {
          "USA": { "2023": 27360.9, "2024": 29168.0, ... },
          "BRA": { "2023": 2173.7, "2024": 2331.4, ... },
          ...
        }
      }
    }

    Returns:
        (inserted, skipped, errors)
    """
    values: dict[str, Any] = data.get("values", {})
    indicator_data: dict[str, dict[str, Any]] = values.get(indicator_code, {})

    if not indicator_data:
        logger.debug("IMF WEO %s: no data in response", indicator_code)
        return 0, 0, 0

    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    for country_code, years_data in indicator_data.items():
        country_name = IMF_COUNTRIES.get(country_code, country_code)

        if not isinstance(years_data, dict):
            continue

        for year_str, val in years_data.items():
            try:
                year = int(year_str)
            except (TypeError, ValueError):
                continue

            # IMF 可能包含预测年份（如 2028, 2029），只取历史数据到当前年+2
            if year > 2028:
                continue

            numeric_val: float | None = None
            if val is not None and val != "":
                try:
                    numeric_val = float(val)
                except (TypeError, ValueError):
                    continue

            try:
                conn.execute(
                    """
                    INSERT INTO imf_weo (year, country_code, country_name, indicator_code, indicator_name, value)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(year, country_code, indicator_code) DO UPDATE SET
                        value=excluded.value,
                        indicator_name=excluded.indicator_name
                    """,
                    (year, country_code, country_name, indicator_code, indicator_name, numeric_val),
                )
                inserted += 1
            except sqlite3.IntegrityError:
                skipped += 1
            except Exception as exc:
                logger.debug("IMF WEO insert error %s/%s/%s: %s", country_code, year, indicator_code, exc)
                errors += 1

    conn.commit()
    return inserted, skipped, errors
