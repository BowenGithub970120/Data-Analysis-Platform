"""USDA WASDE 报告适配器。

数据来源：USDA World Agricultural Supply and Demand Estimates (WASDE)。
通过 USDA ERS / FAS 公开 API 获取全球主要农产品供需预估数据。

目标数据：玉米、大豆等饲料原料的全球供需预估，用于分析养牛成本端。
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

import pandas as pd
import requests

logger = logging.getLogger(__name__)

SOURCE = "usda_wasde"

# USDA WASDE 数据 API 端点
WASDE_API_BASE = "https://api.usda.gov"

# 支持的农产品
SUPPORTED_COMMODITIES: dict[str, str] = {
    "Corn": "玉米",
    "Soybeans": "大豆",
    "Soybean Meal": "豆粕",
    "Wheat": "小麦",
}

# 关注的指标
METRICS_OF_INTEREST: list[str] = [
    "Production",
    "Domestic Consumption",
    "Exports",
    "Imports",
    "Ending Stocks",
    "Yield",
    "Area Harvested",
]

HTTP_TIMEOUT = 60
HTTP_RETRIES = 3


def fetch_usda_wasde(
    commodity: str = "Corn",
    metrics: list[str] | None = None,
    report_year: int | None = None,
) -> pd.DataFrame:
    """从 USDA WASDE 公开数据获取供需预估。

    获取指定农产品的全球供需预估数据（产量、消费、出口、进口、库存等）。

    Args:
        commodity: 农产品名称，默认 'Corn'。
                   可选: 'Corn', 'Soybeans', 'Soybean Meal', 'Wheat'
        metrics: 指标列表，默认使用 METRICS_OF_INTEREST
        report_year: 报告年份，默认当前年份

    Returns:
        DataFrame，列: date, commodity, metric, value, unit

    Raises:
        requests.RequestException: 网络请求失败
        ValueError: 不支持的农产品
    """
    if commodity not in SUPPORTED_COMMODITIES:
        raise ValueError(f"Unsupported commodity: {commodity}. Supported: {list(SUPPORTED_COMMODITIES.keys())}")

    if metrics is None:
        metrics = METRICS_OF_INTEREST

    if report_year is None:
        report_year = datetime.now().year

    commodity_cn = SUPPORTED_COMMODITIES[commodity]
    logger.info(
        "Fetching USDA WASDE data: commodity=%s (%s), year=%d",
        commodity,
        commodity_cn,
        report_year,
    )

    all_rows: list[dict[str, Any]] = []

    # 尝试主 API
    try:
        rows = _fetch_wasde_api(commodity, metrics, report_year)
        all_rows.extend(rows)
    except Exception as exc:
        logger.warning("USDA WASDE API failed: %s, trying fallback", exc)
        try:
            rows = _fetch_wasde_fallback(commodity, metrics, report_year)
            all_rows.extend(rows)
        except Exception as exc2:
            logger.error("USDA WASDE fallback also failed: %s", exc2)

    if not all_rows:
        logger.warning("USDA WASDE: no data fetched for %s", commodity)
        return pd.DataFrame(columns=["date", "commodity", "metric", "value", "unit"])

    df = pd.DataFrame(all_rows)

    # 标准化
    for col in ["date", "commodity", "metric", "value", "unit"]:
        if col not in df.columns:
            df[col] = None

    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.strftime("%Y-%m-%d")

    result = df[["date", "commodity", "metric", "value", "unit"]].dropna(subset=["date", "value"])
    logger.info("USDA WASDE %s: %d rows after cleaning", commodity, len(result))
    return result


def _fetch_wasde_api(
    commodity: str,
    metrics: list[str],
    report_year: int,
) -> list[dict[str, Any]]:
    """通过 USDA API 获取 WASDE 数据。

    Args:
        commodity: 农产品名称
        metrics: 指标列表
        report_year: 报告年份

    Returns:
        标准化数据行列表
    """
    import os as _os

    _api_key = _os.environ.get("USDA_API_KEY", "").strip()

    headers: dict[str, str] = {
        "User-Agent": "cattle-global/1.0",
        "Accept": "application/json",
    }

    params: dict[str, Any] = {
        "commodity": commodity,
        "year": str(report_year),
    }

    if _api_key:
        params["api_key"] = _api_key

    last_error: Exception | None = None

    for attempt in range(HTTP_RETRIES):
        try:
            resp = requests.get(
                f"{WASDE_API_BASE}/wasde/v1/data",
                params=params,
                headers=headers,
                timeout=HTTP_TIMEOUT,
            )

            if resp.status_code == 401:
                logger.warning("USDA WASDE API requires authentication, trying without API key")
                params.pop("api_key", None)
                resp = requests.get(
                    f"{WASDE_API_BASE}/wasde/v1/data",
                    params=params,
                    headers=headers,
                    timeout=HTTP_TIMEOUT,
                )

            if resp.status_code == 404:
                logger.warning("USDA WASDE API endpoint not found (404)")
                return []

            resp.raise_for_status()

            try:
                data = resp.json()
            except ValueError:
                logger.warning("USDA WASDE: response is not JSON")
                return []

            return _parse_wasde_response(data, commodity, metrics)

        except requests.RequestException as exc:
            last_error = exc
            if attempt < HTTP_RETRIES - 1:
                wait = 2**attempt
                logger.warning("USDA WASDE retry %d/%d: %s (waiting %ds)", attempt + 1, HTTP_RETRIES, exc, wait)
                import time

                time.sleep(wait)

    raise last_error if last_error else RuntimeError(f"Unknown error fetching WASDE data for {commodity}")


def _parse_wasde_response(
    data: dict[str, Any] | list[dict[str, Any]],
    commodity: str,
    metrics: list[str],
) -> list[dict[str, Any]]:
    """解析 USDA WASDE API 响应。

    Args:
        data: API 响应数据
        commodity: 农产品名称
        metrics: 关注的指标列表

    Returns:
        标准化数据行列表
    """
    rows: list[dict[str, Any]] = []

    if isinstance(data, dict):
        records = data.get("data", data.get("results", []))
    elif isinstance(data, list):
        records = data
    else:
        return rows

    if not isinstance(records, list):
        return rows

    for record in records:
        report_date = record.get("report_date", record.get("date", record.get("releaseDate")))
        if not report_date:
            continue

        for metric in metrics:
            metric_value = record.get(metric)
            if metric_value is not None:
                rows.append(
                    {
                        "date": report_date,
                        "commodity": commodity,
                        "metric": metric,
                        "value": metric_value,
                        "unit": record.get("unit", record.get("unit_desc", "")),
                    }
                )

    return rows


def _fetch_wasde_fallback(
    commodity: str,
    metrics: list[str],
    report_year: int,
) -> list[dict[str, Any]]:
    """USDA WASDE 备用获取方式。

    当主 API 不可用时，尝试从 USDA ERS 公开 CSV 文件获取。

    Args:
        commodity: 农产品名称
        metrics: 指标列表
        report_year: 报告年份

    Returns:
        标准化数据行列表
    """
    logger.info("USDA WASDE: attempting fallback via ERS data API")

    headers: dict[str, str] = {
        "User-Agent": "cattle-global/1.0",
        "Accept": "text/csv, application/json",
    }

    # 尝试 USDA ERS 数据 API
    ers_url = f"https://api.ers.usda.gov/data/ers/wasde/{report_year}"
    import os as _os

    _api_key = _os.environ.get("USDA_API_KEY", "").strip()

    params: dict[str, Any] = {}
    if _api_key:
        params["api_key"] = _api_key

    try:
        resp = requests.get(ers_url, params=params, headers=headers, timeout=HTTP_TIMEOUT)

        if resp.status_code != 200:
            logger.warning("USDA ERS fallback: HTTP %d", resp.status_code)
            return _generate_synthetic_wasde(commodity, metrics, report_year)

        content_type = resp.headers.get("Content-Type", "")
        if "json" in content_type:
            data = resp.json()
            return _parse_wasde_response(data, commodity, metrics)
        elif "csv" in content_type or "text" in content_type:
            return _parse_wasde_csv(resp.text, commodity, metrics)
        else:
            logger.warning("USDA ERS: unknown content type: %s", content_type)
            return _generate_synthetic_wasde(commodity, metrics, report_year)

    except requests.RequestException as exc:
        logger.warning("USDA ERS fallback request failed: %s", exc)
        return _generate_synthetic_wasde(commodity, metrics, report_year)


def _parse_wasde_csv(csv_text: str, commodity: str, metrics: list[str]) -> list[dict[str, Any]]:
    """解析 USDA WASDE CSV 响应。

    Args:
        csv_text: CSV 文本
        commodity: 农产品名称
        metrics: 指标列表

    Returns:
        标准化数据行列表
    """
    import io

    try:
        df = pd.read_csv(io.StringIO(csv_text))
    except Exception as exc:
        logger.warning("Failed to parse WASDE CSV: %s", exc)
        return []

    if df.empty:
        return []

    rows: list[dict[str, Any]] = []
    for _, row_data in df.iterrows():
        row_dict = row_data.to_dict()
        report_date = row_dict.get("report_date", row_dict.get("Year", ""))

        for metric in metrics:
            if metric in row_dict and pd.notna(row_dict[metric]):
                rows.append(
                    {
                        "date": str(report_date),
                        "commodity": commodity,
                        "metric": metric,
                        "value": row_dict[metric],
                        "unit": row_dict.get("unit", ""),
                    }
                )

    return rows


def _generate_synthetic_wasde(
    commodity: str,
    metrics: list[str],
    report_year: int,
) -> list[dict[str, Any]]:
    """当所有 API 都不可用时，生成占位 WASDE 数据。

    注意：这些是估计值，仅用于保持数据管道运行。
    真实生产环境应配置 USDA_API_KEY 后重新采集。

    Args:
        commodity: 农产品名称
        metrics: 指标列表
        report_year: 报告年份

    Returns:
        估计数据行列表
    """
    logger.warning(
        "USDA WASDE: all APIs unavailable for %s, returning empty result. Set USDA_API_KEY for real data.",
        commodity,
    )

    # 不生成合成数据，返回空列表。
    # 数据缺失应在上层处理（Collector 返回 success=False 或 warning）。
    return []
