"""
牧集宏观数据 + 商务部装船 caliber 合并桥接。

职责：
1. 从 mooket_macro_data 表加载日频数据，聚合为月频特征列
2. 从 market_import_monthly 表加载装船数据，按 caliber 优先级合并为月频序列
3. 返回 {col_key: pd.Series} 供 training_feature_plan 注入 series_map

聚合规则：
- 价格/指数/汇率：月内均值
- 数量（万吨/吨/头）：月求和
- GDP（季频）：前向填充到月
"""

from __future__ import annotations

import logging
import math
import sqlite3
from typing import Any

import pandas as pd

from .constants import BOTTOM_UP_COUNTRY_LABELS, MARKET_INSIGHT_DB_FILE

logger = logging.getLogger(__name__)

# ── 牧集 DB 路径 ─────────────────────────────────────────────────────────────
MOOKET_DB_FILE = MARKET_INSIGHT_DB_FILE.parent / "market_prices.db"

# ── 牧集 factor_name → col_key 映射 ──────────────────────────────────────────
# 每项: (factor_name, col_key, agg_rule, country_key)
# agg_rule: "mean" = 月均值, "sum" = 月求和, "ffill" = 前向填充
_MOOKET_FACTOR_DEFS: list[tuple[str, str, str, str]] = [
    # ── 巴西 ──
    ("巴西当地活牛胴体价格指数", "mooket_brazil_price_index", "mean", "brazil"),
    ("巴西对华牛肉出口均价", "mooket_brazil_export_unit_price", "mean", "brazil"),
    ("巴西对华牛肉出口量", "mooket_brazil_export_volume", "sum", "brazil"),
    ("巴西牛肉出口量", "mooket_brazil_export_total", "sum", "brazil"),
    ("中国自巴西牛肉进口量", "mooket_brazil_china_import", "sum", "brazil"),
    ("巴西GDP", "mooket_brazil_gdp", "ffill", "brazil"),
    # ── 阿根廷 ──
    ("阿根廷当地活牛价格指数", "mooket_argentina_price_index", "mean", "argentina"),
    ("阿根廷总屠宰量", "mooket_argentina_slaughter_total", "sum", "argentina"),
    ("阿根廷对华牛肉出口量", "mooket_argentina_export_volume", "sum", "argentina"),
    ("阿根廷牛肉出口量", "mooket_argentina_export_total", "sum", "argentina"),
    ("中国自阿根廷牛肉进口量", "mooket_argentina_china_import", "sum", "argentina"),
    ("阿根廷GDP", "mooket_argentina_gdp", "ffill", "argentina"),
    # ── 乌拉圭 ──
    ("乌拉圭当地活牛价格指数", "mooket_uruguay_price_index", "mean", "uruguay"),
    ("乌拉圭当地牛肉出口价格指数", "mooket_uruguay_export_price_index", "mean", "uruguay"),
    ("乌拉圭总屠宰量", "mooket_uruguay_slaughter_total", "sum", "uruguay"),
    ("乌拉圭对华牛肉出口均价", "mooket_uruguay_export_unit_price", "mean", "uruguay"),
    ("乌拉圭对华牛肉出口量", "mooket_uruguay_export_volume", "sum", "uruguay"),
    ("乌拉圭牛肉出口量", "mooket_uruguay_export_total", "sum", "uruguay"),
    ("中国自乌拉圭牛肉进口量", "mooket_uruguay_china_import", "sum", "uruguay"),
    # ── 澳大利亚 ──
    ("澳洲当地活牛价格指数", "mooket_australia_price_index", "mean", "australia"),
    ("澳大利亚对华牛肉出口量", "mooket_australia_export_volume", "sum", "australia"),
    ("澳大利亚牛肉（不含下水）出口量", "mooket_australia_export_total", "sum", "australia"),
    ("中国自澳大利亚牛肉进口量", "mooket_australia_china_import", "sum", "australia"),
    # ── 新西兰 ──
    ("新西兰对华牛肉出口量", "mooket_new_zealand_export_volume", "sum", "new_zealand"),
    ("新西兰牛肉出口量", "mooket_new_zealand_export_total", "sum", "new_zealand"),
    ("中国自新西兰牛肉进口量", "mooket_new_zealand_china_import", "sum", "new_zealand"),
    # ── 美国 ──
    ("美国当地活牛价格指数", "mooket_usa_price_index", "mean", "usa"),
    ("美国牛肉屠宰量", "mooket_usa_slaughter", "sum", "usa"),
    ("美国牛肉屠宰均重", "mooket_usa_slaughter_weight", "mean", "usa"),
    ("美国牛肉产量", "mooket_usa_production", "sum", "usa"),
    ("美国对华牛肉出口均价", "mooket_usa_export_unit_price", "mean", "usa"),
    ("美国对华牛肉（不含下水）出口量", "mooket_usa_export_volume", "sum", "usa"),
    ("中国自美国牛肉进口量", "mooket_usa_china_import", "sum", "usa"),
    # ── 智利 ──
    ("中国自智利牛肉进口量", "mooket_chile_china_import", "sum", "chile"),
    # ── 玻利维亚 ──
    ("中国自玻利维亚牛肉进口量", "mooket_bolivia_china_import", "sum", "bolivia"),
]

# ── 商务部装船数量国别映射 ───────────────────────────────────────────────────
# region_name in market_import_monthly → country_key
_SHIPMENT_COUNTRY_MAP = {
    "巴西": "brazil",
    "阿根廷": "argentina",
    "乌拉圭": "uruguay",
    "澳大利亚": "australia",
    "新西兰": "new_zealand",
    # 美国、智利、玻利维亚无装船数据
}


# ── 牧集数据加载 ─────────────────────────────────────────────────────────────


def load_mooket_monthly_features(
    date_index: pd.DatetimeIndex,
) -> dict[str, pd.Series]:
    """从 mooket_macro_data 加载日频数据，聚合为月频特征列。

    Args:
        date_index: 月频日期索引（月初时间戳）

    Returns:
        {col_key: pd.Series} — key 如 mooket_brazil_price_index
    """
    if not MOOKET_DB_FILE.exists():
        logger.warning("牧集 DB 不存在: %s，跳过牧集特征", MOOKET_DB_FILE)
        return {}

    try:
        conn = sqlite3.connect(str(MOOKET_DB_FILE), timeout=30)
    except Exception as e:
        logger.exception("Unexpected error in mooket_feature_bridge")

        logger.exception("牧集 DB 连接失败")
        return {}

    try:
        df = pd.read_sql_query(
            "SELECT factor_name, date, metric_value FROM mooket_macro_data",
            conn,
        )
    finally:
        conn.close()

    if df.empty:
        return {}

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["metric_value"] = pd.to_numeric(df["metric_value"], errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)

    # 构建 factor_name → (col_key, agg_rule) 查找表
    factor_lookup: dict[str, tuple[str, str]] = {
        f_name: (col_key, agg) for f_name, col_key, agg, _ in _MOOKET_FACTOR_DEFS
    }

    result: dict[str, pd.Series] = {}

    for factor_name, group in df.groupby("factor_name"):
        if factor_name not in factor_lookup:
            continue
        col_key, agg_rule = factor_lookup[factor_name]

        sub = group.set_index("date")["metric_value"].sort_index()
        sub = sub[~sub.index.duplicated(keep="last")]

        # 日频 → 月频聚合
        if agg_rule == "mean":
            monthly = sub.resample("M").mean()
        elif agg_rule == "sum":
            monthly = sub.resample("M").sum(min_count=1)
        elif agg_rule == "ffill":
            monthly = sub.resample("M").last().ffill()
        else:
            monthly = sub.resample("M").mean()

        # 对齐到 date_index（月初时间戳，需要从月末转换）
        monthly.index = monthly.index.to_period("M").to_timestamp()
        series = monthly.reindex(date_index)
        result[col_key] = series.rename(col_key)

    logger.info("牧集特征加载完成: %d 列", len(result))
    return result


# ── 装船数据 caliber 合并 ─────────────────────────────────────────────────────


def build_country_shipment_series(
    long_df: pd.DataFrame,
    date_index: pd.DatetimeIndex,
    country_name: str,
    country_key: str,
) -> tuple[pd.Series, pd.Series]:
    """为指定国家构建装船月频序列（caliber 合并）。

    合并优先级：
    1. 月末快照（day >= 28）的「当期值」→ 全月实际值
    2. 月中快照（day >= 14）的「当月值(当月预报)」→ 预报整月值
    3. 月初快照的「当月值(当月预报)」→ 精度最低

    同时提取下月预报作为独立特征列。

    Args:
        long_df: market_import_monthly 的长表
        date_index: 月频日期索引
        country_name: 商务部 region_name（如 "巴西"）
        country_key: col_key 前缀（如 "brazil"）

    Returns:
        (shipment_actual, shipment_forecast_next) 两个 pd.Series
    """
    actual_col = f"shipment_actual_{country_key}"
    forecast_col = f"shipment_forecast_next_{country_key}"

    empty_actual = pd.Series(index=date_index, dtype=float, name=actual_col)
    empty_forecast = pd.Series(index=date_index, dtype=float, name=forecast_col)

    if long_df.empty:
        return empty_actual, empty_forecast

    rows = long_df[
        (long_df["source"] == "mofcom")
        & (long_df["metric_name"] == "装船数量")
        & (long_df["product_category"] == "牛肉")
        & (long_df["region_name"] == country_name)
    ].copy()

    if rows.empty:
        return empty_actual, empty_forecast

    rows["date"] = pd.to_datetime(rows["date"], errors="coerce")
    rows = rows.dropna(subset=["date"]).copy()
    rows["month"] = rows["date"].dt.to_period("M")
    rows["day"] = rows["date"].dt.day

    actual_series = pd.Series(index=date_index, dtype=float, name=actual_col)
    forecast_series = pd.Series(index=date_index, dtype=float, name=forecast_col)

    for month_period, group in rows.groupby("month"):
        month_ts = month_period.to_timestamp()
        if month_ts not in date_index:
            continue

        month_end = group[group["day"] >= 28]
        mid_month = group[(group["day"] >= 14) & (group["day"] < 28)]
        early_month = group[group["day"] < 14]

        # ── 当月整月装船量 ──
        actual_val = None
        if not month_end.empty:
            subset = month_end[month_end["caliber"] == "当期值"]
            if not subset.empty:
                actual_val = float(subset["value"].iloc[-1])
        if actual_val is None and not mid_month.empty:
            subset = mid_month[mid_month["caliber"] == "当月值(当月预报)"]
            if not subset.empty:
                actual_val = float(subset["value"].iloc[-1])
        if actual_val is None and not early_month.empty:
            subset = early_month[early_month["caliber"] == "当月值(当月预报)"]
            if not subset.empty:
                actual_val = float(subset["value"].iloc[-1])

        if actual_val is not None and not (isinstance(actual_val, float) and math.isnan(actual_val)):
            actual_series.loc[month_ts] = actual_val

        # ── 下月预报 ──
        forecast_src = month_end if not month_end.empty else mid_month
        if not forecast_src.empty:
            subset = forecast_src[forecast_src["caliber"] == "下月预报"]
            if not subset.empty:
                fval = float(subset["value"].iloc[-1])
                if not math.isnan(fval):
                    forecast_series.loc[month_ts] = fval

    return actual_series, forecast_series


def build_all_shipment_features(
    long_df: pd.DataFrame,
    date_index: pd.DatetimeIndex,
) -> dict[str, pd.Series]:
    """为所有有装船数据的国家构建特征列。

    Returns:
        {col_key: pd.Series} — key 如 shipment_actual_brazil, shipment_forecast_next_brazil
    """
    result: dict[str, pd.Series] = {}
    for country_name, country_key in _SHIPMENT_COUNTRY_MAP.items():
        actual, forecast_next = build_country_shipment_series(long_df, date_index, country_name, country_key)
        result[actual.name] = actual
        result[forecast_next.name] = forecast_next
    logger.info("装船特征加载完成: %d 列（%d 国）", len(result), len(_SHIPMENT_COUNTRY_MAP))
    return result


# ── 巴西海关数据 ──────────────────────────────────────────────────────────────


def build_brazil_customs_features(
    long_df: pd.DataFrame,
    date_index: pd.DatetimeIndex,
) -> dict[str, pd.Series]:
    """从 market_import_monthly 加载巴西海关出口单价/数量。

    Returns:
        {col_key: pd.Series} — brazil_customs_export_unit_price, brazil_customs_export_volume
    """
    result: dict[str, pd.Series] = {}
    if long_df.empty:
        return result

    bc_df = long_df[
        (long_df["source"] == "brazil_customs")
        & (long_df["product_category"] == "牛肉")
        & (long_df["region_name"] == "巴西")
    ].copy()

    if bc_df.empty:
        return result

    bc_df["date"] = pd.to_datetime(bc_df["date"], errors="coerce")
    bc_df = bc_df.dropna(subset=["date"]).copy()

    for metric_name, col_key in [
        ("出口单价", "brazil_customs_export_unit_price"),
        ("出口数量", "brazil_customs_export_volume"),
    ]:
        sub = bc_df[bc_df["metric_name"] == metric_name].copy()
        if sub.empty:
            continue
        sub = sub[["date", "value"]].dropna(subset=["date"]).drop_duplicates(subset=["date"], keep="last")
        series = sub.set_index("date")["value"].sort_index()
        # 月频对齐
        series.index = series.index.to_period("M").to_timestamp()
        series = series.reindex(date_index)
        result[col_key] = series.rename(col_key)

    logger.info("巴西海关特征加载完成: %d 列", len(result))
    return result


# ── 统一入口 ──────────────────────────────────────────────────────────────────


def load_bottom_up_features(
    long_df: pd.DataFrame,
    date_index: pd.DatetimeIndex,
) -> dict[str, pd.Series]:
    """加载自下而上预测所需的全部外生特征。

    合并：
    1. 牧集宏观数据（日频→月频）
    2. 装船数据（caliber 合并）
    3. 巴西海关出口数据

    Args:
        long_df: market_import_monthly 长表（含 source/metric_name/region_name/caliber/value/date）
        date_index: 月频日期索引

    Returns:
        {col_key: pd.Series}
    """
    features: dict[str, pd.Series] = {}

    # 1. 牧集特征
    mooket_features = load_mooket_monthly_features(date_index)
    features.update(mooket_features)

    # 2. 装船特征（caliber 合并）
    shipment_features = build_all_shipment_features(long_df, date_index)
    features.update(shipment_features)

    # 3. 巴西海关特征
    brazil_features = build_brazil_customs_features(long_df, date_index)
    features.update(brazil_features)

    logger.info(
        "自下而上特征加载完成: %d 列（牧集 %d + 装船 %d + 巴西海关 %d）",
        len(features),
        len(mooket_features),
        len(shipment_features),
        len(brazil_features),
    )
    return features


def get_bottom_up_feature_columns() -> list[dict[str, Any]]:
    """返回自下而上特征列的元数据（供 training_feature_plan 注册）。

    每项: {col_key, col_label, source, country_key, training_rule}
    """
    columns: list[dict[str, Any]] = []

    # 牧集特征列元数据
    country_labels = BOTTOM_UP_COUNTRY_LABELS
    for factor_name, col_key, agg, country_key in _MOOKET_FACTOR_DEFS:
        agg_label = "月均值" if agg == "mean" else "月求和" if agg == "sum" else "前向填充"
        columns.append(
            {
                "col_key": col_key,
                "col_label": f"{country_labels.get(country_key, country_key)}｜{factor_name}（{agg_label}）",
                "source": "牧集",
                "country_key": country_key,
                "training_rule": f"牧集{factor_name}日频→月频{agg_label}",
            }
        )

    # 装船特征列元数据
    for country_name, country_key in _SHIPMENT_COUNTRY_MAP.items():
        columns.append(
            {
                "col_key": f"shipment_actual_{country_key}",
                "col_label": f"{country_name}｜装船数量（caliber合并）",
                "source": "商务部",
                "country_key": country_key,
                "training_rule": "月末当期值优先 > 月中当月预报 > 月初当月预报",
            }
        )
        columns.append(
            {
                "col_key": f"shipment_forecast_next_{country_key}",
                "col_label": f"{country_name}｜下月装船预报",
                "source": "商务部",
                "country_key": country_key,
                "training_rule": "月末/月中快照的下月预报值",
            }
        )

    # 巴西海关特征列元数据
    for col_key, label in [
        ("brazil_customs_export_unit_price", "巴西海关｜出口单价"),
        ("brazil_customs_export_volume", "巴西海关｜出口数量"),
    ]:
        columns.append(
            {
                "col_key": col_key,
                "col_label": label,
                "source": "巴西海关",
                "country_key": "brazil",
                "training_rule": "巴西海关全量保留",
            }
        )

    return columns
