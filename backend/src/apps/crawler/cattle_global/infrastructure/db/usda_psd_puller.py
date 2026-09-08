"""全球 PS&D 拉取器。

职责:
- 调用 USDA FAS PS&D API 拉取 10 国（非中国）数据
- 通过 GlobalPsdRepository 写入独立 SQLite DB
- 写入拉取日志

设计:
- 异步友好(asyncio + run_in_executor 包装 requests)
- 单次拉取只调用 1 次 API(每国 1 次),10 国（非中国）= 10 次 API call
- 单国家失败不影响其他国家(partial success)
- 同进程内单并发(避免触发 USDA API rate limit)

USDA_FAS_API_KEY 未配置时直接抛 ConfigurationError(由调用方决定如何降级)。
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)

from ..adapters.usda_psd import (
    ALL_COMMODITY_CODES,
    TARGET_COUNTRIES,
    _get_api_key,
    fetch_usda_psd_country,
)
from ..shared.config import FORECAST_START_YEAR
from .global_psd_repository import GlobalPsdRepository

logger = logging.getLogger(__name__)


class ConfigurationError(Exception):
    """配置错误(API key 未设置等)。"""


class UsdaPsdPuller:
    """全球 PS&D 拉取器(单例使用,无状态)。"""

    def __init__(self) -> None:
        self._repo = GlobalPsdRepository()

    def _check_api_key(self) -> str:
        """检查 API key 是否设置。"""
        api_key = _get_api_key()
        if not api_key:
            raise ConfigurationError(
                "USDA_FAS_API_KEY environment variable not set. Set it in backend/.env.local before triggering pull."
            )
        return api_key

    async def pull_all(
        self,
        *,
        trigger: str = "manual",
        countries: list[str] | None = None,
        full_refresh: bool = False,
    ) -> dict[str, Any]:
        """拉取 10 国（非中国,默认）或指定国家的 PS&D 数据,写入独立 DB。

        Args:
            trigger: 触发来源标签('manual' / 'admin' / 'cron' / 'cli')
            countries: 国家 ISO 代码列表,None 时使用 TARGET_COUNTRIES 全部 10 国（非中国）
            full_refresh: True 时清空已有数据后重新拉取

        Returns:
            {
                "log_id": int,
                "status": "success" | "partial" | "failed",
                "countries_attempted": int,
                "countries_succeeded": int,
                "records_inserted": int,
                "records_updated": int,
                "duration_seconds": float,
                "error_message": str | None,
                "country_results": [{iso, status, records, error}, ...]
            }
        """
        self._check_api_key()

        target = countries or list(TARGET_COUNTRIES.keys())
        start = time.time()

        if full_refresh:
            for commodity_code in ALL_COMMODITY_CODES:
                self._repo.delete_all(commodity_code)
            logger.info("USDA PSD: full_refresh — cleared all existing psd_data")
        total_inserted = 0
        total_updated = 0
        succeeded_countries: list[str] = []
        country_results: list[dict[str, Any]] = []

        log_id = self._repo.add_pull_log(
            trigger=trigger,
            status="running",
            countries_attempted=len(target),
        )
        logger.info("USDA PSD pull started: trigger=%s, countries=%s", trigger, target)

        # 串行拉取(避免触发 rate limit);每国单独 try/except 实现 partial success
        for iso in target:
            for commodity_code in ALL_COMMODITY_CODES:
                try:
                    # fetch_usda_psd_country 是同步 requests,放 executor 异步化
                    df = await asyncio.get_event_loop().run_in_executor(
                        None,
                        fetch_usda_psd_country,
                        iso,
                        commodity_code,
                        None,  # market_year: 拉所有可用年度
                    )
                    if df is None or df.empty:
                        country_results.append(
                            {
                                "iso": iso,
                                "status": "empty",
                                "records": 0,
                                "error": "API returned no data (or endpoint unreachable)",
                            }
                        )
                        continue

                    # DataFrame → upsert 记录列表
                    records = self._df_to_records(df)
                    inserted, updated = self._repo.upsert_raw(records, commodity_code)
                    total_inserted += inserted
                    total_updated += updated
                    succeeded_countries.append(iso)
                    country_results.append(
                        {
                            "iso": iso,
                            "status": "success",
                            "records": len(records),
                            "inserted": inserted,
                            "updated": updated,
                            "error": None,
                        }
                    )
                    logger.info(
                        "USDA PSD: %s/%s pulled %d records (ins=%d upd=%d)",
                        iso,
                        commodity_code,
                        len(records),
                        inserted,
                        updated,
                    )
                except Exception as exc:
                    logger.warning("USDA PSD: pull failed for %s/%s: %s", iso, commodity_code, exc)
                    country_results.append(
                        {
                            "iso": iso,
                            "status": "failed",
                            "records": 0,
                            "error": str(exc),
                        }
                    )

        duration = time.time() - start
        # 状态判定
        if len(succeeded_countries) == 0:
            status = "failed"
        elif len(succeeded_countries) == len(target):
            status = "success"
        else:
            status = "partial"

        error_msg = None
        failed = [r for r in country_results if r["status"] == "failed"]
        if failed:
            error_msg = f"{len(failed)} countries failed: " + ", ".join(f"{f['iso']}({f['error']})" for f in failed)

        # 回填拉取日志状态
        self._update_log_status(
            log_id,
            status=status,
            countries_succeeded=len(succeeded_countries),
            records_inserted=total_inserted,
            records_updated=total_updated,
            error_message=error_msg,
            duration_seconds=duration,
        )

        logger.info(
            "USDA PSD pull done: status=%s, succeeded=%d/%d, ins=%d upd=%d, dur=%.1fs",
            status,
            len(succeeded_countries),
            len(target),
            total_inserted,
            total_updated,
            duration,
        )

        return {
            "log_id": log_id,
            "status": status,
            "countries_attempted": len(target),
            "countries_succeeded": len(succeeded_countries),
            "records_inserted": total_inserted,
            "records_updated": total_updated,
            "duration_seconds": duration,
            "error_message": error_msg,
            "country_results": country_results,
        }

    def _df_to_records(self, df: Any) -> list[dict[str, Any]]:
        """将 fetch_usda_psd_country 返回的 DataFrame 转成 upsert 记录列表。"""
        records: list[dict[str, Any]] = []
        for _, row in df.iterrows():
            market_year = int(row.get("market_year", 0))
            is_forecast = 1 if market_year >= FORECAST_START_YEAR else 0
            # unit_id：USDA PSD API 不直接提供 unit_id 字段，由 unit_desc 派生。
            # 规则：unit_desc 非空时，取"前置数字 + 单位"拼接去空格大写，如 "1000 HEAD" → "1000HEAD"、
            # "1000 MT" → "1000MT"；无前置数字（如 "HEAD"）则整串去空格大写；空值保留 None。
            # 向后兼容：历史 unit_id 为 None，新增派生值仅在 upsert 时填充该列，不破坏既有查询。
            unit_desc_raw = str(row.get("unit", "1000 MT"))
            unit_id = None
            if unit_desc_raw.strip():
                _tokens = unit_desc_raw.strip().split()
                if _tokens[0].isdigit():
                    unit_id = f"{_tokens[0]}{''.join(_tokens[1:])}".upper()
                else:
                    unit_id = "".join(_tokens).upper()
            records.append(
                {
                    "country_code": str(row.get("country_code", "")).upper(),
                    "market_year": market_year,
                    "attribute_id": _safe_int(row.get("attribute_id")),
                    "attribute_label": str(row.get("attribute_name", "")),
                    "value": _safe_float(row.get("value")),
                    "unit_id": unit_id,
                    "unit_desc": unit_desc_raw,
                    "source": str(row.get("source", "USDA FAS PS&D")),
                    "is_forecast": is_forecast,
                }
            )
        return records

    def _update_log_status(
        self,
        log_id: int,
        *,
        status: str,
        countries_succeeded: int,
        records_inserted: int,
        records_updated: int,
        error_message: str | None,
        duration_seconds: float,
    ) -> None:
        """更新拉取日志的状态字段(完成后回填)。"""
        from .global_psd_db import get_connection

        conn = get_connection()
        try:
            conn.execute(
                """
                UPDATE psd_pull_log
                SET status = ?, countries_succeeded = ?, records_inserted = ?,
                    records_updated = ?, error_message = ?, duration_seconds = ?
                WHERE id = ?
                """,
                (
                    status,
                    countries_succeeded,
                    records_inserted,
                    records_updated,
                    error_message,
                    duration_seconds,
                    log_id,
                ),
            )
            conn.commit()
        finally:
            try:
                _last = get_last_date(conn, "psd_raw", "market_year")
                record_fetch_meta(conn, "usda_psd", last_date=str(_last) if _last else None, row_count=records_inserted)
            except Exception:
                pass
            conn.close()


def _safe_int(v: Any) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _safe_float(v: Any) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None
