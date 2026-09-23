"""USDA WASDE 报告适配器。

数据来源：USDA World Agricultural Supply and Demand Estimates (WASDE)。
通过 USDA ERS / FAS 公开 API 获取全球主要农产品供需预估数据。

覆盖商品：谷物(玉米/大豆/豆粕/小麦) + 肉类(Beef/Pork/Broilers) + 饲料谷物(高粱/大麦/燕麦)。
覆盖维度：World / U.S. / Brazil / Argentina / China 等主要产区。
覆盖指标：Production, Consumption, Exports, Imports, Ending Stocks, Yield, Area Harvested,
           Feed and Residual Use, Season-Average Farm Price, Stocks-to-Use Ratio.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

import pandas as pd

from backend.src.shared.core.ssrf import guard_url
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    fetch_bytes_sync,
)

logger = logging.getLogger(__name__)

SOURCE = "wasde"  # 与 collector source_name 一致

# USDA WASDE 数据 API 端点
WASDE_API_BASE = "https://api.usda.gov"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# WASDE 报告覆盖范围（商品 × 指标 × 地区）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# 支持的农产品（完整 WASDE 覆盖）
SUPPORTED_COMMODITIES: dict[str, str] = {
    # 饲料谷物（原有）
    "Corn": "玉米",
    "Soybeans": "大豆",
    "Soybean Meal": "豆粕",
    "Wheat": "小麦",
    # 饲料谷物（新增）
    "Sorghum": "高粱",
    "Barley": "大麦",
    "Oats": "燕麦",
    # 肉类（新增 — P0: 直接相关的牛业产品）
    "Beef": "牛肉",
    "Pork": "猪肉",
    "Broilers": "肉鸡",
}

# WASDE 报告关注的地区维度
WASDE_REGIONS: list[str] = [
    "World",
    "United States",
    "Brazil",
    "Argentina",
    "China",
    "European Union",
]

# 基础供需指标（适用于所有商品）
METRICS_OF_INTEREST: list[str] = [
    "Production",
    "Domestic Consumption",
    "Exports",
    "Imports",
    "Ending Stocks",
]

# 产量相关指标（仅适用于谷物）
YIELD_METRICS: list[str] = [
    "Yield",
    "Area Harvested",
]

# 饲料用量指标（仅适用于谷物 — P0: 饲料成本关键指标）
FEED_METRICS: list[str] = [
    "Feed and Residual Use",
]

# 价格指标（P0: 市场最关注的 WASDE 指标之一）
PRICE_METRICS: list[str] = [
    "Season-Average Farm Price",
]

# 衍生指标（计算生成，非 WASDE 直接提供）
DERIVED_METRICS: list[str] = [
    "Stocks-to-Use Ratio",  # Ending Stocks / Total Use
]

# ━━━ 上游端点状态（2026-09-14 实测）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1) https://api.usda.gov/wasde/v1/data  —— **DNS 不可解析**（getaddrinfo failed），
#    直连与代理均无法建立连接。该主机并非 USDA 现行 API 域。
# 2) https://api.ers.usda.gov/data/...   —— 可连通，但所有路径均返回
#    HTTP 404 {"error":{"code":"NOT_FOUND"}}，ERS 旧版数据 API **已下线**。
# 结论：WASDE 当前**没有可用的公开 JSON 端点**，属上游废弃，非代码 bug。
# 代码侧已做的两件事：
#   a. 传输层改用 http_client 的 aiohttp 健壮通道（requests/urllib3 在
#      *.usda.gov 上会被 TLS 握手重置为 SSLEOFError，导致原来每次调用都要
#      熬满 3 次慢重试才失败）；
#   b. 4xx/DNS 失败即时返回，并在日志中给出可执行的人工处置建议。
# 建议人工项：改用 FAS PS&D（https://api.fas.usda.gov/api/psd，USDA_FAS_API_KEY
# 已配置且实测可用）——它本身就是 WASDE 的国际供需数据集；或从
# https://www.ers.usda.gov 手工下载 WASDE 数据文件后导入。
WASDE_UPSTREAM_DEPRECATED_HINT = (
    "USDA WASDE: 无可用公开 JSON 端点（api.usda.gov DNS 不可解析；"
    "api.ers.usda.gov 已下线返回 404）。属上游废弃，非代码 bug。"
    "人工处置：改用 FAS PS&D（api.fas.usda.gov/api/psd，凭 USDA_FAS_API_KEY 可用），"
    "或手工下载 ERS 的 WASDE 数据文件导入。"
)

HTTP_TIMEOUT = 60
HTTP_RETRIES = 2


def fetch_usda_wasde(
    commodity: str = "Corn",
    metrics: list[str] | None = None,
    report_year: int | None = None,
    region: str | None = None,
) -> pd.DataFrame:
    """从 USDA WASDE 公开数据获取供需预估。

    获取指定农产品的全球供需预估数据（产量、消费、出口、进口、库存等）。

    Args:
        commodity: 农产品名称，默认 'Corn'。
                   可选: 见 SUPPORTED_COMMODITIES
        metrics: 指标列表。默认: 基础供需指标 + 谷物额外指标(产量/饲料/价格)
        report_year: 报告年份，默认当前年份
        region: 地区过滤。None = 所有地区，指定则仅返回该地区数据。
                可选: World, United States, Brazil, Argentina, China, European Union

    Returns:
        DataFrame，列: date, commodity, region, metric, value, unit

    Raises:
        requests.RequestException: 网络请求失败
        ValueError: 不支持的农产品
    """
    if commodity not in SUPPORTED_COMMODITIES:
        raise ValueError(f"Unsupported commodity: {commodity}. Supported: {list(SUPPORTED_COMMODITIES.keys())}")

    if report_year is None:
        report_year = datetime.now().year

    # 智能指标选择：谷物类有额外指标，肉类只有基础供需
    if metrics is None:
        is_grain = commodity in ("Corn", "Soybeans", "Soybean Meal", "Wheat", "Sorghum", "Barley", "Oats")
        metrics = list(METRICS_OF_INTEREST)
        if is_grain:
            metrics.extend(YIELD_METRICS)
            metrics.extend(FEED_METRICS)
            metrics.extend(PRICE_METRICS)

    commodity_cn = SUPPORTED_COMMODITIES[commodity]
    region_info = f", region={region}" if region else " (all regions)"
    logger.info(
        "Fetching USDA WASDE data: commodity=%s (%s), year=%d%s",
        commodity,
        commodity_cn,
        report_year,
        region_info,
    )

    all_rows: list[dict[str, Any]] = []

    # 尝试主 API
    try:
        rows = _fetch_wasde_api(commodity, metrics, report_year, region)
        all_rows.extend(rows)
    except Exception as exc:
        logger.warning("USDA WASDE API failed: %s, trying fallback", exc)
        try:
            rows = _fetch_wasde_fallback(commodity, metrics, report_year, region)
            all_rows.extend(rows)
        except Exception as exc2:
            logger.error("USDA WASDE fallback also failed: %s", exc2)

    if not all_rows:
        logger.warning("USDA WASDE: no data fetched for %s", commodity)
        return pd.DataFrame(columns=["date", "commodity", "region", "metric", "value", "unit"])

    df = pd.DataFrame(all_rows)

    # 标准化
    for col in ["date", "commodity", "region", "metric", "value", "unit"]:
        if col not in df.columns:
            df[col] = None

    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.strftime("%Y-%m-%d")

    # 计算衍生指标: Stocks-to-Use Ratio
    df = _compute_derived_metrics(df)

    result = df[["date", "commodity", "region", "metric", "value", "unit"]].dropna(subset=["date", "value"])
    logger.info("USDA WASDE %s: %d rows after cleaning", commodity, len(result))
    return result


def _compute_derived_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """计算 WASDE 衍生指标（如 Stocks-to-Use Ratio）。

    Stocks-to-Use Ratio = Ending Stocks / (Domestic Consumption + Exports)
    这是 CBOT 定价的核心指标之一。
    """
    if df.empty:
        return df

    try:
        # 按 commodity + region + date 分组计算
        grouped = df.groupby(["commodity", "region", "date"])
        derived_rows: list[dict[str, Any]] = []

        for (commodity, region, date), group in grouped:
            group_dict = dict(zip(group["metric"], group["value"], strict=False))
            ending_stocks = group_dict.get("Ending Stocks")
            domestic_consumption = group_dict.get("Domestic Consumption")
            exports = group_dict.get("Exports")

            total_use = None
            if domestic_consumption is not None and exports is not None:
                total_use = domestic_consumption + exports
            elif domestic_consumption is not None:
                total_use = domestic_consumption
            elif exports is not None:
                total_use = exports

            if ending_stocks is not None and total_use and total_use > 0:
                stocks_to_use = ending_stocks / total_use
                derived_rows.append(
                    {
                        "date": date,
                        "commodity": commodity,
                        "region": region,
                        "metric": "Stocks-to-Use Ratio",
                        "value": round(stocks_to_use, 4),
                        "unit": "ratio",
                    }
                )

        if derived_rows:
            derived_df = pd.DataFrame(derived_rows)
            df = pd.concat([df, derived_df], ignore_index=True)

    except Exception as exc:
        logger.warning("Failed to compute derived WASDE metrics: %s", exc)

    return df


def _fetch_wasde_api(
    commodity: str,
    metrics: list[str],
    report_year: int,
    region: str | None = None,
) -> list[dict[str, Any]]:
    """通过 USDA API 获取 WASDE 数据。

    Args:
        commodity: 农产品名称
        metrics: 指标列表
        report_year: 报告年份
        region: 地区过滤（None = 所有地区）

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

    if region:
        params["region"] = region

    if _api_key:
        params["api_key"] = _api_key

    last_error: Exception | None = None

    for attempt in range(HTTP_RETRIES):
        try:
            # 2026-09-14: requests(urllib3) 在 *.usda.gov 上会被 TLS 握手重置
            # （SSLEOFError UNEXPECTED_EOF_WHILE_READING）；改用共享的 aiohttp
            # 健壮通道（直连优先→代理回退），并让 4xx/DNS 失败快速返回。
            guard_url(f"{WASDE_API_BASE}/wasde/v1/data")
            raw = fetch_bytes_sync(
                f"{WASDE_API_BASE}/wasde/v1/data",
                params=params,
                headers=headers,
                timeout=HTTP_TIMEOUT,
                retries=1,
                as_text=True,
            )
            try:
                data = json.loads(raw)
            except ValueError:
                logger.warning("USDA WASDE: response is not JSON")
                return []

            return _parse_wasde_response(data, commodity, metrics, region)

        except Exception as exc:
            last_error = exc
            msg = str(exc)
            if "HTTP 404" in msg or "HTTP 400" in msg or "HTTP 401" in msg or "HTTP 403" in msg:
                logger.warning("%s (endpoint=%s)", WASDE_UPSTREAM_DEPRECATED_HINT, WASDE_API_BASE)
                return []
            if "getaddrinfo" in msg or "Name or service not known" in msg or "DNS" in msg.upper():
                logger.warning("%s (DNS 不可解析: %s)", WASDE_UPSTREAM_DEPRECATED_HINT, WASDE_API_BASE)
                return []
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
    region: str | None = None,
) -> list[dict[str, Any]]:
    """解析 USDA WASDE API 响应。

    Args:
        data: API 响应数据
        commodity: 农产品名称
        metrics: 关注的指标列表
        region: 地区过滤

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

        # 提取 region 字段（WASDE 响应中可能的键名）
        record_region = region or record.get("region", record.get("area", record.get("country", "World")))

        for metric in metrics:
            metric_value = record.get(metric)
            if metric_value is not None:
                rows.append(
                    {
                        "date": report_date,
                        "commodity": commodity,
                        "region": record_region,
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
    region: str | None = None,
) -> list[dict[str, Any]]:
    """USDA WASDE 备用获取方式。

    当主 API 不可用时，尝试从 USDA ERS 公开 CSV 文件获取。

    Args:
        commodity: 农产品名称
        metrics: 指标列表
        report_year: 报告年份
        region: 地区过滤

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
    if region:
        params["region"] = region

    try:
        guard_url(ers_url)
        raw = fetch_bytes_sync(
            ers_url,
            params=params,
            headers=headers,
            timeout=HTTP_TIMEOUT,
            retries=1,
            as_text=True,
        )
        data = json.loads(raw)
        return _parse_wasde_response(data, commodity, metrics)

    except Exception as exc:
        msg = str(exc)
        if "HTTP 4" in msg or "getaddrinfo" in msg:
            logger.warning("%s (fallback endpoint=%s)", WASDE_UPSTREAM_DEPRECATED_HINT, ers_url)
        else:
            logger.warning("USDA ERS fallback request failed: %s", exc)
        return _generate_synthetic_wasde(commodity, metrics, report_year, region)


def _parse_wasde_csv(
    csv_text: str, commodity: str, metrics: list[str], region: str | None = None
) -> list[dict[str, Any]]:
    """解析 USDA WASDE CSV 响应。

    Args:
        csv_text: CSV 文本
        commodity: 农产品名称
        metrics: 指标列表
        region: 地区过滤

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

        # 从 CSV 中提取 region
        record_region = region or row_dict.get("region", row_dict.get("area", row_dict.get("country", "World")))

        for metric in metrics:
            if metric in row_dict and pd.notna(row_dict[metric]):
                rows.append(
                    {
                        "date": str(report_date),
                        "commodity": commodity,
                        "region": record_region,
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
    region: str | None = None,
) -> list[dict[str, Any]]:
    """当所有 API 都不可用时，返回空结果。

    注意：不生成合成数据，数据缺失应在上层处理。
    真实生产环境应配置 USDA_API_KEY 后重新采集。

    Args:
        commodity: 农产品名称
        metrics: 指标列表
        report_year: 报告年份
        region: 地区过滤

    Returns:
        空列表
    """
    logger.warning(
        "USDA WASDE: all APIs unavailable for %s (region=%s), returning empty result. Set USDA_API_KEY for real data.",
        commodity,
        region or "all",
    )

    return []
