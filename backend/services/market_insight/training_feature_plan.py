"""
预置模式训练特征策略：
- 为 insight 设置页提供训练口径特征下拉
- 为训练入口构建实际使用的月度数据集

注意：该模块只服务训练链路，不影响 data 菜单的牛肉进口筛选 schema。
"""

from __future__ import annotations

import re
import sqlite3
from collections import defaultdict
from typing import Any

import numpy as np
import pandas as pd

from .available_columns import _SOURCE_ORDER, _build_group_tree

_FORCED_HUIYI_COUNTRIES = (
    "美国",
    "巴西",
    "阿根廷",
    "乌拉圭",
    "澳大利亚",
    "新西兰",
)
# 仅允许已知牛肉出口国进入 selected_countries，防止中国省份/关区混入
_HUIYI_EXPORT_COUNTRY_WHITELIST = frozenset(
    {
        "美国",
        "巴西",
        "阿根廷",
        "乌拉圭",
        "澳大利亚",
        "新西兰",
        "多民族玻利维亚国",
        "玻利维亚",
        "智利",
        "加拿大",
        "墨西哥",
        "印度",
        "巴拉圭",
        "俄罗斯",
        "哥斯达黎加",
        "巴拿马",
        "尼加拉瓜",
        "洪都拉斯",
        "南非",
        "纳米比亚",
        "博茨瓦纳",
        "英国",
        "法国",
        "德国",
        "意大利",
        "西班牙",
        "荷兰",
        "比利时",
        "丹麦",
        "爱尔兰",
        "塞尔维亚",
        "波兰",
        "立陶宛",
        "白俄罗斯",
        "乌克兰",
        "日本",
        "韩国",
        "泰国",
        "越南",
    }
)
_MFOCOM_BEEF_ARRIVE_ALIAS_MAP = {
    "当期值": "arrive_actual",
    "当月值(当月预报)": "arrive_forecast_current",
    "下月预报": "arrive_forecast_next",
    "下期预报": "arrive_forecast_phase_next",
}
_MFOCOM_BEEF_SHIPMENT_ALIAS_MAP = {
    "当期值": "shipment_actual_total",
    "当月值(当月预报)": "shipment_forecast_current_total",
    "下月预报": "shipment_forecast_next_total",
}
_TRAINING_ORDERED_FIELDS_MAP = {
    "商务部": ["product_category", "metric_name", "caliber"],
    "海关总署": ["metric_name", "caliber"],
    "汇易网": ["metric_name", "region_scope"],
    "巴西海关": ["metric_name", "region_name"],
}
from .constants import COUNTRY_CONFIG

_COUNTRY_ALIAS: dict[str, str] = {
    # 核心6国：从 COUNTRY_CONFIG 自动生成（中文label → country_key）
    **{v["label"]: k for k, v in COUNTRY_CONFIG.items() if k != "other_countries"},
    # 额外别名：玻利维亚/智利归入 other_countries 前的遗留映射
    "玻利维亚": "huiyi_country_玻利维亚",
    "多民族玻利维亚国": "huiyi_country_玻利维亚",
    "智利": "huiyi_country_智利",
}


def _normalize_col_label(metric_name: str, caliber: str, display_label: str) -> str:
    parts: list[str] = []
    if metric_name:
        parts.append(metric_name)
    if caliber:
        parts.append(caliber)
    if display_label and display_label != "合计":
        parts.append(display_label)
    return "｜".join(parts)


def _extract_hs_digits(product: str | None) -> str:
    matched = re.search(r"[（(](\d{4,8})[）)]", str(product or ""))
    return matched.group(1) if matched else ""


def _load_long_df(conn: sqlite3.Connection) -> pd.DataFrame:
    df = pd.read_sql_query(
        """
        SELECT date, source, product_category, metric_name, caliber, trade_mode,
               region_name, region_scope, value, field_name
        FROM market_import_monthly
        """,
        conn,
    )
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)


def _build_base_dates(long_df: pd.DataFrame) -> pd.DatetimeIndex:
    if long_df.empty:
        return pd.DatetimeIndex([])
    dates = pd.to_datetime(long_df["date"], errors="coerce").dropna()
    if dates.empty:
        return pd.DatetimeIndex([])
    # 训练入口按月建模，若同月存在 1 日 / 15 日 / 月末等多条记录，统一折叠到该月
    # 的月初时间戳，避免 history_window=48 被误解释为“最近 48 行日期”而不是
    # “最近 48 个自然月”，从而把有效 total_import 样本数稀释掉。
    monthly = dates.dt.to_period("M").drop_duplicates().sort_values()
    return pd.DatetimeIndex(monthly.dt.to_timestamp())


def _empty_series(date_index: pd.DatetimeIndex, name: str) -> pd.Series:
    return pd.Series(index=date_index, dtype=float, name=name)


def _build_series_from_rows(rows: pd.DataFrame, date_index: pd.DatetimeIndex, name: str) -> pd.Series:
    if rows.empty:
        return _empty_series(date_index, name)
    deduped = rows[["date", "value"]].dropna(subset=["date"]).drop_duplicates(subset=["date"], keep="last")
    series = deduped.set_index("date")["value"].sort_index()
    return series.reindex(date_index).rename(name)


def _build_sum_series(rows: pd.DataFrame, date_index: pd.DatetimeIndex, name: str) -> pd.Series:
    if rows.empty:
        return _empty_series(date_index, name)
    grouped = rows.groupby("date")["value"].sum(min_count=1).sort_index()
    return grouped.reindex(date_index).rename(name)


def _build_ratio_series(
    numerator_rows: pd.DataFrame,
    denominator_rows: pd.DataFrame,
    date_index: pd.DatetimeIndex,
    name: str,
) -> pd.Series:
    numerator = _build_sum_series(numerator_rows, date_index, f"{name}__num")
    denominator = _build_sum_series(denominator_rows, date_index, f"{name}__den")
    result = numerator / denominator.replace({0: np.nan})
    return result.rename(name)


def _build_explicit_or_sum_series(
    explicit_rows: pd.DataFrame,
    detail_rows: pd.DataFrame,
    date_index: pd.DatetimeIndex,
    name: str,
) -> pd.Series:
    explicit_series = _build_series_from_rows(explicit_rows, date_index, name)
    if explicit_series.notna().any():
        return explicit_series
    return _build_sum_series(detail_rows, date_index, name)


def _coverage_ratio(series: pd.Series) -> float:
    if series.empty:
        return 0.0
    return float(series.notna().mean())


def _parse_preset_columns(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    from .available_columns import get_available_target_columns

    _ = conn
    return get_available_target_columns()


def _make_training_column(
    *,
    key: str,
    source: str,
    metric_name: str,
    caliber: str = "",
    product_category: str = "",
    region_name: str = "合计",
    region_scope: str = "all",
    display_label: str = "",
    col_label: str | None = None,
    coverage_ratio: float | None = None,
    training_rule: str = "",
) -> dict[str, Any]:
    label = col_label or _normalize_col_label(metric_name, caliber, display_label or region_name)
    return {
        "col_key": key,
        "col_label": label,
        "source": source,
        "product_category": product_category,
        "metric_name": metric_name,
        "caliber": caliber,
        "region_name": region_name,
        "region_scope": region_scope,
        "display_label": display_label or region_name,
        "coverage_ratio": round(float(coverage_ratio or 0.0), 4),
        "training_rule": training_rule,
    }


def _build_target_series(long_df: pd.DataFrame, date_index: pd.DatetimeIndex) -> dict[str, pd.Series]:
    result: dict[str, pd.Series] = {}
    huiyi_df = long_df[long_df["source"] == "huiyi"].copy()
    quantity_rows = huiyi_df[huiyi_df["metric_name"] == "进口数量"].copy()
    explicit_total_rows = quantity_rows[quantity_rows["region_name"] == "合计"]
    detail_country_rows = quantity_rows[quantity_rows["region_name"] != "合计"]
    total_import = _build_explicit_or_sum_series(explicit_total_rows, detail_country_rows, date_index, "total_import")
    result["total_import"] = total_import
    result["frozen_import_total"] = total_import.rename("frozen_import_total")

    amount_rows = huiyi_df[(huiyi_df["metric_name"] == "进口金额") & (huiyi_df["region_name"] == "合计")]
    result["frozen_import_amount"] = _build_series_from_rows(amount_rows, date_index, "frozen_import_amount")
    result["frozen_import_price"] = _build_ratio_series(
        numerator_rows=amount_rows,
        denominator_rows=explicit_total_rows if not explicit_total_rows.empty else detail_country_rows,
        date_index=date_index,
        name="frozen_import_price",
    )
    result["import_yoy"] = (result["total_import"] / result["total_import"].shift(12) - 1.0) * 100.0
    result["import_yoy"] = result["import_yoy"].rename("import_yoy")

    mofcom_df = long_df[long_df["source"] == "mofcom"].copy()
    for caliber, alias in _MFOCOM_BEEF_ARRIVE_ALIAS_MAP.items():
        rows = mofcom_df[
            (mofcom_df["product_category"] == "牛肉")
            & (mofcom_df["metric_name"] == "到港数量")
            & (mofcom_df["caliber"] == caliber)
        ]
        explicit = rows[rows["region_name"] == "合计"]
        detail = rows[rows["region_name"] != "合计"]
        result[alias] = _build_explicit_or_sum_series(explicit, detail, date_index, alias)

    for caliber, alias in _MFOCOM_BEEF_SHIPMENT_ALIAS_MAP.items():
        rows = mofcom_df[
            (mofcom_df["product_category"] == "牛肉")
            & (mofcom_df["metric_name"] == "装船数量")
            & (mofcom_df["caliber"] == caliber)
        ]
        explicit = rows[rows["region_name"] == "合计"]
        detail = rows[rows["region_name"] != "合计"]
        result[alias] = _build_explicit_or_sum_series(explicit, detail, date_index, alias)

    return result


def _build_training_artifacts() -> tuple[
    pd.DatetimeIndex, dict[str, pd.Series], list[dict[str, Any]], list[dict[str, Any]]
]:
    from .constants import MARKET_INSIGHT_DB_FILE

    if not MARKET_INSIGHT_DB_FILE.exists():
        return pd.DatetimeIndex([]), {}, [], []

    with sqlite3.connect(str(MARKET_INSIGHT_DB_FILE), timeout=30) as conn:
        long_df = _load_long_df(conn)
        if long_df.empty:
            return pd.DatetimeIndex([]), {}, [], []

        date_index = _build_base_dates(long_df)
        raw_columns = _parse_preset_columns(conn)
        series_map: dict[str, pd.Series] = _build_target_series(long_df, date_index)
        feature_columns: list[dict[str, Any]] = []
        dropped_columns: list[dict[str, Any]] = []

        def register_column(
            meta: dict[str, Any], series: pd.Series, *, drop_if_coverage_below: float | None = None
        ) -> None:
            coverage = _coverage_ratio(series)
            if drop_if_coverage_below is not None and coverage <= drop_if_coverage_below:
                dropped_columns.append(
                    {
                        **meta,
                        "coverage_ratio": round(coverage, 4),
                        "drop_reason": f"覆盖率不超过 {int(drop_if_coverage_below * 100)}%",
                    }
                )
                return
            series_map[meta["col_key"]] = series.rename(meta["col_key"])
            meta["coverage_ratio"] = round(coverage, 4)
            feature_columns.append(meta)

        def raw_series(field_name: str) -> pd.Series:
            rows = long_df[long_df["field_name"] == field_name]
            return _build_series_from_rows(rows, date_index, field_name)

        # 先把可作为目标列的预置别名也加入特征计划，便于在目标列变化时继续参与特征选择。
        target_meta = [
            (
                "total_import",
                "汇易网",
                "进口数量",
                "当月值",
                "冻牛肉",
                "合计",
                "all",
                "合计",
                "汇易网总进口量（训练合计）",
            ),
            (
                "arrive_actual",
                "商务部",
                "到港数量",
                "当期值",
                "牛肉",
                "合计",
                "all",
                "合计",
                "商务部牛肉到港数量（当期合计）",
            ),
            (
                "arrive_forecast_current",
                "商务部",
                "到港数量",
                "当月值(当月预报)",
                "牛肉",
                "合计",
                "all",
                "合计",
                "商务部牛肉到港数量（当月预报合计）",
            ),
            (
                "arrive_forecast_next",
                "商务部",
                "到港数量",
                "下月预报",
                "牛肉",
                "合计",
                "all",
                "合计",
                "商务部牛肉到港数量（下月预报合计）",
            ),
            (
                "arrive_forecast_phase_next",
                "商务部",
                "到港数量",
                "下期预报",
                "牛肉",
                "合计",
                "all",
                "合计",
                "商务部牛肉到港数量（下期预报合计）",
            ),
            (
                "import_yoy",
                "汇易网",
                "进口数量",
                "去年同比",
                "冻牛肉",
                "合计",
                "all",
                "合计",
                "汇易网进口数量同比（训练派生）",
            ),
            (
                "frozen_import_total",
                "汇易网",
                "进口数量",
                "当月值",
                "冻牛肉",
                "合计",
                "all",
                "合计",
                "冻牛肉进口量（训练合计）",
            ),
            (
                "frozen_import_amount",
                "汇易网",
                "进口金额",
                "当月值",
                "冻牛肉",
                "合计",
                "all",
                "合计",
                "冻牛肉进口金额（训练合计）",
            ),
            (
                "frozen_import_price",
                "汇易网",
                "进口均价",
                "当月值",
                "冻牛肉",
                "合计",
                "all",
                "合计",
                "冻牛肉进口均价（金额/数量重算）",
            ),
            (
                "shipment_actual_total",
                "商务部",
                "装船数量",
                "当期值",
                "牛肉",
                "合计",
                "all",
                "合计",
                "商务部牛肉装船数量（当期合计）",
            ),
            (
                "shipment_forecast_current_total",
                "商务部",
                "装船数量",
                "当月值(当月预报)",
                "牛肉",
                "合计",
                "all",
                "合计",
                "商务部牛肉装船数量（当月预报合计）",
            ),
            (
                "shipment_forecast_next_total",
                "商务部",
                "装船数量",
                "下月预报",
                "牛肉",
                "合计",
                "all",
                "合计",
                "商务部牛肉装船数量（下月预报合计）",
            ),
        ]
        for key, source, metric, caliber, product, region, scope, display, rule in target_meta:
            if key not in series_map:
                continue
            register_column(
                _make_training_column(
                    key=key,
                    source=source,
                    metric_name=metric,
                    caliber=caliber,
                    product_category=product,
                    region_name=region,
                    region_scope=scope,
                    display_label=display,
                    training_rule=rule,
                ),
                series_map[key],
            )

        # 原始列 + 规则压缩
        for col in raw_columns:
            source = str(col.get("source") or "")
            product = str(col.get("product_category") or "")
            metric = str(col.get("metric_name") or "")
            caliber = str(col.get("caliber") or "")
            field_name = str(col.get("col_key") or "")

            if not field_name:
                continue

            if source == "巴西海关":
                register_column(
                    {
                        **col,
                        "training_rule": "巴西海关全量保留",
                    },
                    raw_series(field_name),
                )
                continue

            if source == "商务部":
                if product == "牛肉" and metric == "到港数量" and caliber in _MFOCOM_BEEF_ARRIVE_ALIAS_MAP:
                    continue
                if product == "牛副产品" and metric in {"到港数量", "装船数量"}:
                    continue
                if product == "牛肉" and metric == "装船数量":
                    register_column(
                        {
                            **col,
                            "training_rule": "商务部牛肉装船数量保留明细，但覆盖率不超过50%时弃用",
                        },
                        raw_series(field_name),
                        drop_if_coverage_below=0.5,
                    )
                    continue
                register_column({**col, "training_rule": "原始列按训练口径保留"}, raw_series(field_name))
                continue

            if source == "海关总署":
                if metric == "进口数量":
                    continue
                register_column({**col, "training_rule": "海关总署非进口数量列按原始口径保留"}, raw_series(field_name))
                continue

            if source == "汇易网":
                if metric in {"进口数量", "进口金额", "进口均价"}:
                    continue
                register_column({**col, "training_rule": "汇易网非核心进口口径按原始列保留"}, raw_series(field_name))
                continue

        # 商务部总量规则
        mofcom_df = long_df[long_df["source"] == "mofcom"].copy()
        for caliber, alias in _MFOCOM_BEEF_ARRIVE_ALIAS_MAP.items():
            register_column(
                _make_training_column(
                    key=alias,
                    source="商务部",
                    product_category="牛肉",
                    metric_name="到港数量",
                    caliber=caliber,
                    region_name="合计",
                    region_scope="all",
                    display_label="合计",
                    training_rule="商务部牛肉到港数量使用合计值",
                ),
                series_map.get(alias, _empty_series(date_index, alias)),
            )

        byproduct_rows = mofcom_df[
            (mofcom_df["product_category"] == "牛副产品") & (mofcom_df["metric_name"].isin(["到港数量", "装船数量"]))
        ]
        for (metric, caliber), rows in byproduct_rows.groupby(["metric_name", "caliber"]):
            key = f"训练:商务部:牛副产品:{metric}:{caliber}:合计"
            explicit = rows[rows["region_name"] == "合计"]
            detail = rows[rows["region_name"] != "合计"]
            series = _build_explicit_or_sum_series(explicit, detail, date_index, key)
            register_column(
                _make_training_column(
                    key=key,
                    source="商务部",
                    product_category="牛副产品",
                    metric_name=str(metric),
                    caliber=str(caliber),
                    region_name="合计",
                    region_scope="all",
                    display_label="合计",
                    training_rule="商务部牛副产品到港/装船数量统一使用合计值",
                ),
                series,
            )

        # 海关总署进口数量统一合计
        customs_df = long_df[(long_df["source"] == "customs") & (long_df["metric_name"] == "进口数量")].copy()
        if not customs_df.empty:
            customs_df["hs_digits"] = customs_df["product_category"].map(_extract_hs_digits)
            for caliber, rows in customs_df.groupby("caliber"):
                explicit = rows[rows["region_name"] == "合计"]
                detail = rows[
                    (rows["trade_mode"].fillna("") == "")
                    & (rows["region_scope"] == "product")
                    & (rows["hs_digits"].map(len) == 8)
                ]
                key = f"训练:海关总署:进口数量:{caliber}:合计"
                series = _build_explicit_or_sum_series(explicit, detail, date_index, key)
                register_column(
                    _make_training_column(
                        key=key,
                        source="海关总署",
                        product_category="合计",
                        metric_name="进口数量",
                        caliber=str(caliber),
                        region_name="合计",
                        region_scope="all",
                        display_label="合计",
                        training_rule="海关总署进口数量统一使用合计值；缺少合计时按8位HS明细求和",
                    ),
                    series,
                )

        # 汇易网国家 + 其他国家 + 金额合计 + 加权均价
        huiyi_df = long_df[long_df["source"] == "huiyi"].copy()
        huiyi_qty = huiyi_df[(huiyi_df["metric_name"] == "进口数量") & (huiyi_df["region_name"] != "合计")].copy()
        country_means: dict[str, float] = {}
        latest_12_dates = date_index[-12:] if len(date_index) > 12 else date_index
        for country_name, rows in huiyi_qty.groupby("region_name"):
            series = _build_sum_series(rows, date_index, str(country_name))
            country_means[str(country_name)] = float(series.reindex(latest_12_dates).mean(skipna=True) or 0.0)
        ranked_countries = [item[0] for item in sorted(country_means.items(), key=lambda kv: kv[1], reverse=True)]
        selected_countries = []
        seen_countries: set[str] = set()
        for country in [*_FORCED_HUIYI_COUNTRIES, *ranked_countries]:
            if (
                country in country_means
                and country not in seen_countries
                and country in _HUIYI_EXPORT_COUNTRY_WHITELIST
            ):
                seen_countries.add(country)
                selected_countries.append(country)
                if len(selected_countries) >= 10:
                    break

        total_import_series = series_map.get("total_import", _empty_series(date_index, "total_import"))
        selected_country_total = _empty_series(date_index, "selected_country_total")
        for country in selected_countries:
            rows = huiyi_qty[huiyi_qty["region_name"] == country]
            key = _COUNTRY_ALIAS.get(country, f"huiyi_country_{country}")
            series = _build_sum_series(rows, date_index, key)
            selected_country_total = selected_country_total.add(series, fill_value=0)
            register_column(
                _make_training_column(
                    key=key,
                    source="汇易网",
                    product_category="冻牛肉",
                    metric_name="进口数量",
                    caliber="当月值",
                    region_name=country,
                    region_scope="country",
                    display_label=country,
                    training_rule="汇易网进口数量保留强制国家和最近12个月均值排名靠前国家",
                ),
                series,
            )

        other_series = total_import_series.subtract(selected_country_total, fill_value=np.nan)
        other_series[other_series < 0] = 0
        series_map["other_countries"] = other_series.rename("other_countries")
        register_column(
            _make_training_column(
                key="other_countries",
                source="汇易网",
                product_category="冻牛肉",
                metric_name="进口数量",
                caliber="当月值",
                region_name="其他国家",
                region_scope="country",
                display_label="其他国家",
                training_rule="汇易网未入选国家合并为其他国家",
            ),
            other_series,
        )

        register_column(
            _make_training_column(
                key="frozen_import_amount",
                source="汇易网",
                product_category="冻牛肉",
                metric_name="进口金额",
                caliber="当月值",
                region_name="合计",
                region_scope="all",
                display_label="合计",
                training_rule="汇易网进口金额统一使用合计值",
            ),
            series_map.get("frozen_import_amount", _empty_series(date_index, "frozen_import_amount")),
        )
        register_column(
            _make_training_column(
                key="frozen_import_price",
                source="汇易网",
                product_category="冻牛肉",
                metric_name="进口均价",
                caliber="当月值",
                region_name="合计",
                region_scope="all",
                display_label="合计",
                training_rule="汇易网进口均价按金额/数量重算",
            ),
            series_map.get("frozen_import_price", _empty_series(date_index, "frozen_import_price")),
        )

        # ── 自下而上分国预测特征注入 ──────────────────────────────────
        # 牧集宏观数据（日频→月频）+ 装船 caliber 合并 + 巴西海关
        from .mooket_feature_bridge import get_bottom_up_feature_columns, load_bottom_up_features

        bottom_up_features = load_bottom_up_features(long_df, date_index)
        bottom_up_meta = {m["col_key"]: m for m in get_bottom_up_feature_columns()}
        for col_key, series in bottom_up_features.items():
            if col_key in series_map:
                continue  # 避免重复
            meta = bottom_up_meta.get(col_key, {})
            register_column(
                {
                    "col_key": col_key,
                    "col_label": meta.get("col_label", col_key),
                    "source": meta.get("source", "自下而上"),
                    "product_category": "",
                    "metric_name": "",
                    "caliber": "",
                    "region_name": meta.get("country_key", ""),
                    "region_scope": "country",
                    "display_label": meta.get("country_key", ""),
                    "coverage_ratio": round(float(_coverage_ratio(series)), 4),
                    "training_rule": meta.get("training_rule", "自下而上特征"),
                },
                series,
            )

        # ── 供给端外生特征注入 ────────────────────────────────────────
        # 6国供给端数据（SECEX/IBGE/MAGyP/INAC/MLA/NZ slaughter/USDA）
        from .cattle_feature_bridge import get_cattle_feature_columns, load_cattle_supply_features

        cattle_features = load_cattle_supply_features(date_index)
        cattle_meta = {m["col_key"]: m for m in get_cattle_feature_columns()}
        for col_key, series in cattle_features.items():
            if col_key in series_map:
                continue
            meta = cattle_meta.get(col_key, {})
            register_column(
                {
                    "col_key": col_key,
                    "col_label": meta.get("col_label", col_key),
                    "source": meta.get("source", "供给端"),
                    "product_category": "",
                    "metric_name": "",
                    "caliber": "",
                    "region_name": meta.get("country_key", ""),
                    "region_scope": "country",
                    "display_label": meta.get("country_key", ""),
                    "coverage_ratio": round(float(_coverage_ratio(series)), 4),
                    "training_rule": meta.get("training_rule", "供给端外生特征"),
                },
                series,
            )

        # 去重：同 key 保留最后一个定义（通常是规则列覆盖原始预置别名）
        deduped_columns: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        for col in reversed(feature_columns):
            key = str(col.get("col_key") or "")
            if not key or key in seen_keys:
                continue
            seen_keys.add(key)
            deduped_columns.append(col)
        deduped_columns.reverse()
        return date_index, series_map, deduped_columns, dropped_columns


def get_training_feature_plan() -> dict[str, Any]:
    date_index, series_map, columns, dropped_columns = _build_training_artifacts()
    if len(date_index) == 0:
        return {
            "data_source_mode": "preset",
            "columns": [],
            "feature_tree": [],
            "dropped_columns": [],
            "sample_months": 0,
        }

    source_map: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for col in columns:
        source_map[str(col.get("source") or "其他")].append(col)

    feature_tree: list[dict[str, Any]] = []
    for source_name in _SOURCE_ORDER:
        source_cols = source_map.get(source_name, [])
        if not source_cols:
            continue
        children = _build_group_tree(
            source_cols,
            _TRAINING_ORDERED_FIELDS_MAP.get(source_name, ["metric_name", "caliber"]),
            source_name,
        )
        feature_tree.append(
            {
                "value": f"__train_{source_name}",
                "label": source_name,
                "isDataSource": True,
                "children": children,
            }
        )

    return {
        "data_source_mode": "preset",
        "columns": columns,
        "feature_tree": feature_tree,
        "dropped_columns": dropped_columns,
        "sample_months": int(len(date_index)),
        "resolved_feature_keys": sorted(series_map.keys()),
    }


def build_preset_training_dataset(
    selected_feature_columns: list[str] | None = None,
    target_col: str = "total_import",
) -> tuple[pd.DataFrame, list[str], dict[str, Any]]:
    date_index, series_map, columns, dropped_columns = _build_training_artifacts()
    if len(date_index) == 0:
        return pd.DataFrame(columns=["date", target_col]), [], {"columns": [], "dropped_columns": dropped_columns}

    frame_map: dict[str, pd.Series] = {"date": pd.Series(date_index, index=date_index, name="date")}
    for key, series in series_map.items():
        if key == "date":
            continue
        frame_map[key] = series.reindex(date_index).rename(key)
    monthly_df = pd.concat(frame_map.values(), axis=1).reset_index(drop=True)

    if target_col not in monthly_df.columns:
        raise ValueError(f"训练目标列不存在：{target_col}")

    available_feature_keys = [str(col.get("col_key") or "") for col in columns if str(col.get("col_key") or "")]
    if selected_feature_columns:
        chosen = [key for key in selected_feature_columns if key in monthly_df.columns and key != target_col]
    else:
        chosen = [key for key in available_feature_keys if key in monthly_df.columns and key != target_col]

    keep_cols = ["date", target_col, *chosen]
    keep_cols = [col for col in keep_cols if col in monthly_df.columns]
    monthly_df = monthly_df[keep_cols].copy()
    return monthly_df, chosen, {"columns": columns, "dropped_columns": dropped_columns}
