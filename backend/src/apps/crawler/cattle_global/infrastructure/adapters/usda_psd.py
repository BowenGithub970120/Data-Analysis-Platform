"""USDA FAS PS&D (Production, Supply & Distribution) 适配器。

数据来源：USDA Foreign Agricultural Service - Production, Supply and Distribution Online。
通过 https://api.fas.usda.gov/api/psd/ 公开 REST API 拉取全球多年×多国×多商品供需数据。

目标商品：Beef and Veal（牛肉），商品代码由 /api/psd/commodities 获取，
当前已确认 Beef and Veal = "0111000"。

5 个核心指标 (USDA PS&D 标准字段):
  - Production             产量
  - Imports                进口量
  - Exports                出口量
  - Domestic Consumption   国内消费量
  - Ending Stocks          期末库存

环境变量:
  - USDA_FAS_API_KEY: USDA FAS PS&D API 密钥。需到 https://api.fas.usda.gov/ 申请。
                     无 key 时 adapter 优雅降级(返回空 DataFrame + WARNING 日志)。

无 Excel / 文件下载依赖,纯 REST API 数据流。
"""

from __future__ import annotations

import logging
import os
from typing import Any

import pandas as pd
import requests

logger = logging.getLogger(__name__)

SOURCE = "usda_psd"

# USDA FAS PS&D API 根地址
PSD_API_BASE = "https://api.fas.usda.gov/api/psd"

# Beef and Veal 商品代码(USDA PS&D commodity code)
# 0111000 = Beef and Veal, Carcass Weight Equivalent
BEEF_VEAL_COMMODITY_CODE = "0111000"

# 5 个核心供需指标 attribute_id (USDA PS&D 数据库内部 attribute id)
# 这些 id 由 USDA PS&D 内部数据模型定义,前端展示时映射为中文
PSD_ATTRIBUTES_OF_INTEREST: dict[str, dict[str, str]] = {
    "production": {
        "name_zh": "产量",
        "unit": "千吨 (Carcass Weight Equivalent)",
        "color": "#5B8DEF",
    },
    "imports": {
        "name_zh": "进口量",
        "unit": "千吨 (CWE)",
        "color": "#22C55E",
    },
    "exports": {
        "name_zh": "出口量",
        "unit": "千吨 (CWE)",
        "color": "#F59E0B",
    },
    "domesticConsumption": {
        "name_zh": "国内消费",
        "unit": "千吨 (CWE)",
        "color": "#EF4444",
    },
    "endingStocks": {
        "name_zh": "期末库存",
        "unit": "千吨 (CWE)",
        "color": "#8B5CF6",
    },
}

# 10 国 PS&D 国家代码 (USDA PS&D 内部 country code)
# 这些与 2 位 ISO 代码映射, USDA 数据库使用自定义 3-4 位代码
# 映射见 _map_country_code()
TARGET_COUNTRIES: dict[str, str] = {
    "US": "美国",
    "BR": "巴西",
    "AR": "阿根廷",
    "UY": "乌拉圭",
    "AU": "澳大利亚",
    "NZ": "新西兰",
    "EU": "欧盟",
    "IN": "印度",
    "MX": "墨西哥",
    "RU": "俄罗斯",
}

HTTP_TIMEOUT = 60
HTTP_RETRIES = 3


def _get_api_key() -> str:
    """读取 USDA_FAS_API_KEY 环境变量。

    Returns:
        API key 字符串(可能为空)。空时 adapter 优雅降级。
    """
    return os.environ.get("USDA_FAS_API_KEY", "").strip()


def _map_country_code(iso_code: str) -> str | None:
    """ISO 2-letter 代码 → USDA PS&D 内部 country code。

    USDA PS&D 使用 4 位数字 country code (如美国 = 1210)。
    此映射基于 USDA FAS 官方 ISO → PS&D 转换表。
    如需更多国家可在此扩展。

    Args:
        iso_code: ISO 3166-1 alpha-2 国家代码(如 'US', 'CN')

    Returns:
        USDA PS&D 内部 country code,或 None(未知国家)
    """
    # USDA FAS PS&D 4 位 country code 映射(2026-07-11 扩展至 10 国)
    iso_to_psd = {
        "US": "1210",  # United States
        "BR": "0070",  # Brazil
        "AR": "0050",  # Argentina
        "UY": "1350",  # Uruguay
        "AU": "0020",  # Australia
        "NZ": "1140",  # New Zealand
        "CN": "1010",  # China (Mainland)
        "EU": "4700",  # EU-27(USDA 内部将欧盟视为单一主体)
        "IN": "0800",  # India(含水牛肉 carabeef)
        "MX": "1100",  # Mexico
        "RU": "1240",  # Russia
    }
    return iso_to_psd.get(iso_code.upper())


def _psd_request(endpoint: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]] | None:
    """调用 USDA PS&D API 的通用方法。

    Args:
        endpoint: 相对路径(如 'countries' / 'country')
        params: query string 参数

    Returns:
        解析后的 JSON 列表,失败返回 None(让调用者决定如何降级)
    """
    api_key = _get_api_key()
    if not api_key:
        logger.warning(
            "USDA PSD: USDA_FAS_API_KEY environment variable not set, "
            "skipping API call (graceful degradation to empty data)"
        )
        return None

    url = f"{PSD_API_BASE}/{endpoint}"
    headers: dict[str, str] = {
        "User-Agent": "cattle-global/1.0",
        "Accept": "application/json",
        "X-Api-Key": api_key,
    }

    last_error: Exception | None = None
    for attempt in range(HTTP_RETRIES):
        try:
            resp = requests.get(url, params=params or {}, headers=headers, timeout=HTTP_TIMEOUT)

            if resp.status_code == 401 or resp.status_code == 403:
                logger.warning(
                    "USDA PSD: API key invalid or unauthorized (HTTP %d). Check USDA_FAS_API_KEY value.",
                    resp.status_code,
                )
                return None

            if resp.status_code == 404:
                logger.warning("USDA PSD: endpoint not found: %s", url)
                return None

            resp.raise_for_status()
            data = resp.json()

            if isinstance(data, list):
                return data
            if isinstance(data, dict):
                # 一些 endpoint 包裹在 {data: [...]} 或 {results: [...]} 中
                for key in ("data", "results", "records"):
                    if key in data and isinstance(data[key], list):
                        return data[key]
                return [data]
            return None

        except requests.RequestException as exc:
            last_error = exc
            if attempt < HTTP_RETRIES - 1:
                wait = 2**attempt
                logger.warning(
                    "USDA PSD: retry %d/%d for %s: %s (waiting %ds)",
                    attempt + 1,
                    HTTP_RETRIES,
                    url,
                    exc,
                    wait,
                )
                import time

                time.sleep(wait)

    logger.error("USDA PSD: all retries failed for %s: %s", url, last_error)
    return None


def list_psd_commodities() -> list[dict[str, Any]]:
    """列出 USDA PS&D 数据库中所有商品(诊断用)。

    Returns:
        商品列表 [{commodityCode, commodityName, ...}, ...],失败时返回空列表。
    """
    data = _psd_request("commodities")
    return data or []


def list_psd_countries() -> list[dict[str, Any]]:
    """列出 USDA PS&D 数据库中所有国家(诊断用)。

    Returns:
        国家列表 [{countryCode, countryName, ...}, ...],失败时返回空列表。
    """
    data = _psd_request("countries")
    return data or []


def fetch_usda_psd_country(
    country_iso: str,
    commodity_code: str = BEEF_VEAL_COMMODITY_CODE,
    market_year: int | None = None,
    *,
    all_attributes: bool = True,
) -> pd.DataFrame:
    """从 USDA FAS PS&D API 拉取单国单商品多年供需数据。

    Args:
        country_iso: ISO 3166-1 alpha-2 国家代码(US / BR / AR / UY / AU / NZ / CN)
        commodity_code: USDA PS&D 商品代码(默认 Beef and Veal = 0111000)
        market_year: 指定市场年度(如 2024);None 表示拉所有可用年度
        all_attributes: True=返回所有 attribute,False=只返回 5 个核心 attribute

    Returns:
        DataFrame,列: country_code, market_year, attribute_id, attribute_name,
                     value, unit, source, fetched_at
        失败时返回空 DataFrame(不抛异常,优雅降级)。
    """
    psd_country_code = _map_country_code(country_iso)
    if psd_country_code is None:
        logger.warning("USDA PSD: unknown country ISO code '%s'", country_iso)
        return pd.DataFrame(
            columns=[
                "country_code",
                "market_year",
                "attribute_id",
                "attribute_name",
                "value",
                "unit",
                "source",
                "fetched_at",
            ]
        )

    params: dict[str, Any] = {
        "commodityCode": commodity_code,
        "countryCode": psd_country_code,
    }
    if market_year is not None:
        params["marketYear"] = str(market_year)

    raw = _psd_request("country", params=params)
    if not raw:
        return pd.DataFrame(
            columns=[
                "country_code",
                "market_year",
                "attribute_id",
                "attribute_name",
                "value",
                "unit",
                "source",
                "fetched_at",
            ]
        )

    rows: list[dict[str, Any]] = []
    from datetime import datetime

    fetched_at = datetime.now().isoformat(timespec="seconds")

    for rec in raw:
        attr_id = str(rec.get("attributeId", rec.get("attribute_id", "")))
        attr_label = rec.get("attributeLabel", rec.get("attribute", ""))
        if not all_attributes:
            # 只保留 5 个核心 attribute
            if attr_label not in PSD_ATTRIBUTES_OF_INTEREST:
                continue
        try:
            value = float(rec.get("value", 0))
        except (TypeError, ValueError):
            continue

        rows.append(
            {
                "country_code": country_iso.upper(),
                "market_year": int(rec.get("marketYear", rec.get("market_year", 0))),
                "attribute_id": attr_id,
                "attribute_name": attr_label,
                "value": value,
                "unit": rec.get("unitDescription", rec.get("unit", "1000 MT")),
                "source": "USDA FAS PS&D",
                "fetched_at": fetched_at,
            }
        )

    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.sort_values(["market_year", "attribute_name"]).reset_index(drop=True)
    logger.info(
        "USDA PSD: fetched %d rows for country=%s, commodity=%s",
        len(df),
        country_iso,
        commodity_code,
    )
    return df


def fetch_usda_psd_all_countries(
    market_year: int | None = None,
    countries: list[str] | None = None,
) -> dict[str, pd.DataFrame]:
    """批量拉取多国 Beef and Veal PS&D 数据。

    Args:
        market_year: 指定市场年度;None 表示拉所有可用年度
        countries: ISO 国家代码列表;None 表示使用 TARGET_COUNTRIES 全部 7 国

    Returns:
        {country_iso: DataFrame, ...} 字典,失败国家对应空 DataFrame。
    """
    if countries is None:
        countries = list(TARGET_COUNTRIES.keys())

    result: dict[str, pd.DataFrame] = {}
    for iso in countries:
        try:
            df = fetch_usda_psd_country(iso, market_year=market_year)
            result[iso] = df
        except Exception as exc:
            logger.error("USDA PSD: fetch failed for %s: %s", iso, exc)
            result[iso] = pd.DataFrame()
    return result


def pivot_psd_to_5metrics(df: pd.DataFrame) -> dict[str, dict[int, float | None]]:
    """将 PS&D 长表 → 5 指标嵌套字典(适配前端 GlobalBalanceData 接口)。

    Args:
        df: fetch_usda_psd_country 返回的 DataFrame

    Returns:
        {
            'production': {2020: 1234.5, 2021: 1250.0, ...},
            'imports': {...},
            'exports': {...},
            'domesticConsumption': {...},
            'endingStocks': {...}
        }
        缺失年度值为 None(非 0,以便前端识别"无数据"与"数据为 0")
    """
    result: dict[str, dict[int, float | None]] = {key: {} for key in PSD_ATTRIBUTES_OF_INTEREST.keys()}
    if df.empty:
        return result

    # USDA PS&D attribute label → 我们 5 指标键名的映射
    label_to_key = {
        "Production": "production",
        "Imports": "imports",
        "Exports": "exports",
        "Domestic Consumption": "domesticConsumption",
        "Ending Stocks": "endingStocks",
    }

    for _, row in df.iterrows():
        attr_label = str(row.get("attribute_name", ""))
        key = label_to_key.get(attr_label)
        if key is None:
            continue
        year = int(row.get("market_year", 0))
        try:
            value = float(row.get("value"))
        except (TypeError, ValueError):
            value = None
        result[key][year] = value

    return result
