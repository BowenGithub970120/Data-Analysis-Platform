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

import json
import logging
import os
from typing import Any

import pandas as pd

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    fetch_bytes_sync,
)
from backend.src.shared.core.ssrf import guard_url

logger = logging.getLogger(__name__)

SOURCE = "fas_psd"  # 与 collector source_name 一致

# USDA FAS PS&D API 根地址
PSD_API_BASE = "https://api.fas.usda.gov/api/psd"

# Beef and Veal 商品代码(USDA PS&D commodity code)
# 0111000 = Beef and Veal, Carcass Weight Equivalent
BEEF_VEAL_COMMODITY_CODE = "0111000"

# Cattle and Calves 商品代码(USDA PS&D commodity code)
# 0011000 = Cattle and Calves
CATTLE_COMMODITY_CODE = "0011000"

# 所有目标商品代码
ALL_COMMODITY_CODES = [BEEF_VEAL_COMMODITY_CODE, CATTLE_COMMODITY_CODE]

# USDA PS&D 数据库 attributeId → 指标名称映射。
# 2026-07-11: 新 API 不再返回 attributeName/attributeLabel 字段，
# 需通过 attributeId → name 映射获取指标名称。
# USDA PS&D 数据库中不同商品类型有各自独立的 attributeId 集合，
# 同一 attributeId 在不同商品下可能表示完全不同的指标，
# 因此必须按 commodity_code 分表映射。

# 牛肉 Beef and Veal (0111000) attributeId → 名称映射
# 2026-07-12: USDA 新 API attr 20 = Beginning Stocks (美国验证: 2026=262千吨)
#             attr 125 ≠ Beginning Stocks (是 Total Domestic Consumption - Exports 的衍生值)
_BEEF_ATTRIBUTE_MAP: dict[int, str] = {
    28: "Production",  # 产量 (千吨 CWE)
    20: "Beginning Stocks",  # 期初库存 (仅US有数据, 其他国为0)
    57: "Imports",  # 进口量
    86: "Total Supply (Gross)",  # 总供给(粗)=Production+Imports, 不含库存
    88: "Exports",  # 出口量
    125: "Total Domestic Consumption",  # 国内消费总量 = Beg+Prod+Imp-Exp-End
    176: "Ending Stocks",  # 期末库存
    178: "Total Distribution",  # 总分配量 (=消费+期末, 不含出口)
}

# 活牛 Cattle and Calves (0011000) attributeId → 名称映射
# 基于 USDA GAIN Report BR2024-0023 反推验证 (2023 年数据):
#   attr_id | API Value  | 应匹配指标
#     20     | 194,365    | Total Cattle Beg. Stocks
#     23     | 38,960     | Dairy Cows Beg. Stocks
#     25     | 55,280     | Beef Cows Beg. Stocks
#     28     | 48,000     | Production (Calf Crop)
#     57     | 0          | Total Imports
#     86     | 242,365    | Total Supply
#     88     | 582        | Total Exports
#     117    | 44,410     | Total Slaughter
#     118    | 11,540     | Cow Slaughter
#     122    | 310        | Calf Slaughter
#     172    | 4,801      | Loss and Residual
#     176    | 192,572    | Ending Inventories
#     178    | 242,365    | Total Distribution
_CATTLE_ATTRIBUTE_MAP: dict[int, str] = {
    20: "Total Cattle Beg. Stocks",  # 期初库存
    23: "Dairy Cows Beg. Stocks",  # 奶牛-母牛
    25: "Beef Cows Beg. Stocks",  # 肉牛-母牛
    28: "Production (Calf Crop)",  # 新生牛犊
    57: "Total Imports",  # 进口量
    86: "Total Supply",  # 总供应量
    88: "Total Exports",  # 出口量
    117: "Total Slaughter",  # 屠宰量合计
    118: "Cow Slaughter",  # 母牛屠宰
    122: "Calf Slaughter",  # 小牛屠宰
    172: "Loss and Residual",  # 损失量
    176: "Ending Inventories",  # 期末库存
    178: "Total Distribution",  # 总分配量
}

# 向后兼容: 牛肉商品默认映射表 (供旧代码中直接引用 _PSD_ATTRIBUTE_MAP 使用)
_PSD_ATTRIBUTE_MAP: dict[int, str] = _BEEF_ATTRIBUTE_MAP


def _get_attribute_map(commodity_code: str) -> dict[int, str]:
    """根据商品代码返回正确的 attributeId → 名称映射表。

    Args:
        commodity_code: USDA PS&D 商品代码 (0111000=牛肉, 0011000=活牛)

    Returns:
        attributeId → 名称映射字典
    """
    if commodity_code == CATTLE_COMMODITY_CODE:
        return _CATTLE_ATTRIBUTE_MAP
    return _BEEF_ATTRIBUTE_MAP


# 我们关注的 5 个核心指标(attributeId → 前端 key)
_PSD_CORE_ATTRIBUTE_IDS: dict[int, str] = {
    28: "production",
    57: "imports",
    88: "exports",
    86: "domesticConsumption",
    176: "endingStocks",
}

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

# 10 国（非中国）PS&D 国家代码 (USDA PS&D 内部 country code)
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
    "CH": "中国",
}

# 单请求超时：PS&D 单国单年度响应很小（<100KB），60s 足够。
# 2026-09-14: 原值 600s × 3 次重试 × N 国 N 年 会直接突破 base_collector 的
# 整源超时上限（fas_psd 本轮即因 600s 超时判 FAIL），故收紧到 60s 并靠重试兜底。
HTTP_TIMEOUT = 60
HTTP_RETRIES = 3


def _get_api_key() -> str:
    """读取 USDA_FAS_API_KEY 环境变量。

    Returns:
        API key 字符串(可能为空)。空时 adapter 优雅降级。
    """
    return os.environ.get("USDA_FAS_API_KEY", "").strip()


def _map_country_code(iso_code: str) -> str | None:
    """ISO 2-letter 代码 → USDA PS&D API country code。

    USDA FAS 新 RESTful API 使用 USDA 自定义 2-letter country code。
    大部分国家直接用 ISO 3166-1 alpha-2 代码即可,
    但 AU→AS, EU→E4, RU→RS 必须使用 USDA 自己的代码。

    Args:
        iso_code: ISO 3166-1 alpha-2 国家代码(如 'US', 'CN')

    Returns:
        USDA API country code,或 None(未知国家)
    """
    # USDA FAS PS&D country code 映射(2026-07-11 更新至新 RESTful API 代码)
    # 注意: 新 API 使用 USDA 自定义 2-letter country code (非 ISO 代码),
    #       也不再支持旧版 4-digit PSD code。AU/EU/RU 必须使用 USDA 自己的代码。
    # 其他国家(US/BR/AR/UY/NZ/IN/MX/CH)用 ISO 代码即可正常工作。
    iso_to_psd = {
        "US": "US",  # United States
        "BR": "BR",  # Brazil
        "AR": "AR",  # Argentina
        "UY": "UY",  # Uruguay
        "AU": "AS",  # Australia (USDA code: AS, NOT ISO AU)
        "NZ": "NZ",  # New Zealand
        "CN": "CN",  # China (Mainland)
        "CH": "CH",  # China
        "EU": "E4",  # EU-27 (USDA code: E4, NOT ISO EU)
        "IN": "IN",  # India
        "MX": "MX",  # Mexico
        "RU": "RS",  # Russia (USDA code: RS, NOT ISO RU)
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
    # 2026-12-03: FAS OpenData 要求 header="API_KEY"（全大写无 X- 前缀）
    # 旧 "X-Api-Key" 不被 FAS 网关识别 → 403 Bad API Key
    headers: dict[str, str] = {
        "User-Agent": "cattle-global/1.0",
        "Accept": "application/json",
        "API_KEY": api_key,
    }

    last_error: Exception | None = None
    for attempt in range(HTTP_RETRIES):
        try:
            # 2026-09-14: requests(urllib3) 对 api.fas.usda.gov 的 TLS 握手会被重置
            # （SSLEOFError UNEXPECTED_EOF_WHILE_READING），单请求 600s 超时 × 3 次重试
            # 直接把整源拖到 base_collector 的 600s 上限之外。
            # 改走共享的 aiohttp 健壮通道（直连优先→代理回退），单请求 60s。
            guard_url(url)
            raw = fetch_bytes_sync(
                url,
                params=params or {},
                headers=headers,
                timeout=HTTP_TIMEOUT,
                retries=2,
                as_text=True,
            )
            data = json.loads(raw)

            if isinstance(data, list):
                return data
            if isinstance(data, dict):
                # 一些 endpoint 包裹在 {data: [...]} 或 {results: [...]} 中
                for key in ("data", "results", "records"):
                    if key in data and isinstance(data[key], list):
                        return data[key]
                return [data]
            return None

        except Exception as exc:
            # 401/403(无效 key) 与 404(端点不存在) 是确定性错误，不重试
            msg = str(exc)
            if "HTTP 401" in msg or "HTTP 403" in msg:
                logger.warning(
                    "USDA PSD: API key invalid or unauthorized (%s). Check USDA_FAS_API_KEY value.",
                    msg,
                )
                return None
            if "HTTP 404" in msg:
                logger.warning("USDA PSD: endpoint not found: %s", url)
                return None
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

    2026-07-11: USDA API 路径已从旧版 query-param 格式
        `/api/psd/country?commodityCode=...&countryCode=...`
        升级为 RESTful 路径格式
        `/api/psd/commodity/{code}/country/{iso}/year/{year}`
        且不支持不带 year 的全量拉取，需按年循环。

    Args:
        country_iso: ISO 3166-1 alpha-2 国家代码(US / BR / AR / UY / AU / NZ / CN)
        commodity_code: USDA PS&D 商品代码(默认 Beef and Veal = 0111000)
        market_year: 指定市场年度(如 2024);None 表示拉所有可用年度(2010-当前)
        all_attributes: True=返回所有 attribute,False=只返回 5 个核心 attribute

    Returns:
        DataFrame,列: country_code, market_year, attribute_id, attribute_name,
                     value, unit, source, fetched_at
        失败时返回空 DataFrame(不抛异常,优雅降级)。
    """
    country_iso_upper = country_iso.upper()
    from datetime import datetime

    # 将 ISO 代码映射为 USDA API 使用的 country code
    # 大部分国家直接用 ISO 代码即可,但 AU→AS, EU→E4, RU→RS 必须用 USDA 自己的代码
    api_code = _map_country_code(country_iso_upper) or country_iso_upper

    columns = [
        "country_code",
        "market_year",
        "attribute_id",
        "attribute_name",
        "value",
        "unit",
        "source",
        "fetched_at",
    ]

    # 确定拉取年度范围: 2010 起至当前年度(PS&D 可能有未来预测年度)
    if market_year is not None:
        years = [market_year]
    else:
        current_year = datetime.now().year
        years = list(range(2010, current_year + 2))  # +2 覆盖预测年度

    fetched_at = datetime.now().isoformat(timespec="seconds")
    all_rows: list[dict[str, Any]] = []
    seen: set[tuple[str, int, str]] = set()  # (iso, year, attr_label) 去重

    # 根据 commodity_code 选择正确的 attributeId → 名称映射表
    attr_map = _get_attribute_map(commodity_code)

    for year in years:
        endpoint = f"commodity/{commodity_code}/country/{api_code}/year/{year}"
        raw = _psd_request(endpoint)
        if not raw:
            continue

        for rec in raw:
            # 新 API 响应: {commodityCode, countryCode, marketYear, calendarYear,
            #               month, attributeId, unitId, value}
            # 没有 attributeName 字段，需通过 attr_map 映射
            attr_id = int(rec.get("attributeId", 0))
            attr_label = attr_map.get(attr_id, f"Unknown({attr_id})")

            if not all_attributes:
                # 只保留 5 个核心 attribute
                if attr_id not in _PSD_CORE_ATTRIBUTE_IDS:
                    continue
            try:
                value = float(rec.get("value", 0))
            except (TypeError, ValueError):
                continue

            market_yr = int(rec.get("marketYear", rec.get("market_year", year)))
            key = (country_iso_upper, market_yr, attr_label)
            if key in seen:
                continue
            seen.add(key)

            all_rows.append(
                {
                    "country_code": country_iso_upper,
                    "market_year": market_yr,
                    "attribute_id": attr_id,
                    "attribute_name": attr_label,
                    "value": value,
                    "unit": rec.get("unitDescription", rec.get("unit", "1000 MT")),
                    "source": "USDA FAS PS&D",
                    "fetched_at": fetched_at,
                }
            )

    if not all_rows:
        return pd.DataFrame(columns=columns)

    df = pd.DataFrame(all_rows)
    df = df.sort_values(["market_year", "attribute_name"]).reset_index(drop=True)
    logger.info(
        "USDA PSD: fetched %d rows for country=%s, commodity=%s (%d years queried)",
        len(df),
        country_iso_upper,
        commodity_code,
        len(years),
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
    # 同时支持旧版 attribute_name (英文)和新版 attributeId 映射
    label_to_key = {
        "Production": "production",
        "Imports": "imports",
        "Exports": "exports",
        "Total Domestic Consumption": "domesticConsumption",
        "Ending Stocks": "endingStocks",
        "Domestic Consumption": "domesticConsumption",  # 旧版别名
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
