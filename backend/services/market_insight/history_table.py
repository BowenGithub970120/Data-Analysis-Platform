"""
历史行情表：长表架构（SQLite 读写、Excel 结构分析、字段解析、透视、分页查询）

重构说明
────────────
v2: 宽表 → 长表重构
- 上传时解析列名 → 展开为结构化长表行（market_import_monthly）
- 查询用 SQL WHERE + 索引代替 pandas 全量过滤
- API 响应格式不变，前端零改动
- 字典系统可关联（product_category / region_name → dict_items）
v3: 模块化拆分
- history_table_sync.py: 上传同步 + 阿根廷自动计算
- history_table_parse.py: 字段解析（商务部/汇易网/海关总署/巴西海关）
- history_table_pivot.py: 透视构建 + 分页查询 + 公共API
- history_table.py (本文件): 重导出 + 预测计算 + 宽表兼容 + 巴西出口
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .config import get_market_insight_runtime_config, get_market_insight_source_config
from .constants import DEFAULT_RUNTIME_CONFIG, _json_safe
from .excel_parser import summarize_data_quality
from .orchestrator import _build_market_insight_result

# ── 重导出：子模块公共接口 ──────────────────────────────────────────────────
from .history_table_sync import (
    sync_market_insight_excel_to_sqlite,
    _get_market_insight_db_path,
    _ensure_long_table,
    _sync_sheet_to_long_table,
    _read_sheet_raw,
    _get_header_row_index,
    _build_raw_headers,
    _normalize_series_dates,
    _calculate_argentina_mofcom_beef_shipment,
    REGION_SCOPE_COUNTRIES,
    REGION_SCOPE_PROVINCES,
    _infer_region_scope,
)
from .history_table_parse import (
    _normalize_sheet_name,
    _parse_history_field_name,
    _parse_mofcom_field,
    _parse_huiyi_field,
    _parse_customs_field,
    _parse_brazil_customs_field,
    _normalize_label_text,
    _format_customs_product_display,
    _strip_customs_product_code,
    CALIBER_KEYWORDS,
    METRIC_KEYWORDS,
)
from .history_table_pivot import (
    get_market_insight_history_table,
    _get_available_history_sheets,
    _build_history_sheet_payload,
    _build_history_filter_options_long,
    _get_pivot_dimension,
    _sort_pivot_columns,
    _infer_unit_from_meta,
)

# ── 常量（对外导出）───────────────────────────────────────────────────────────
from .history_table_pivot import (
    SOURCE_TABLES,
    HISTORY_FILTER_LABELS,
    PIVOT_DIMENSION_LABELS,
)

logger = logging.getLogger(__name__)

# ── Excel 结构分析 ────────────────────────────────────────────────────────────
from .history_table_sync import (
    _read_sheet_raw,
    _get_header_row_index,
    _build_raw_headers,
    _normalize_series_dates,
)
from .history_table_parse import METRIC_KEYWORDS, CALIBER_KEYWORDS


def _infer_segment_role(position: int, values: list[str]) -> str:
    if position == 0:
        return "product_category"
    if any(value in METRIC_KEYWORDS for value in values):
        return "metric_name"
    if any(value in CALIBER_KEYWORDS for value in values):
        return "caliber"
    return "region_name"


def analyze_excel_structure(excel_path: str | Path, sheet_name: str) -> dict[str, Any]:
    raw = _read_sheet_raw(excel_path, sheet_name)
    normalized_sheet_name = _normalize_sheet_name(sheet_name)
    if raw.empty:
        return {
            "sheet_name": normalized_sheet_name,
            "raw_sheet_name": sheet_name,
            "header_row_index": 0,
            "row_count": 0,
            "column_count": 0,
            "segments": [],
        }
    header_row_index = _get_header_row_index(raw)
    headers = _build_raw_headers(raw, header_row_index)
    data_rows = raw.iloc[header_row_index + 1 :].copy()
    date_series = (
        _normalize_series_dates(data_rows.iloc[:, 0]).dropna()
        if raw.shape[1]
        else pd.Series(dtype="datetime64[ns]")
    )
    segments_by_pos: dict[int, set[str]] = {}
    for col in headers[1:]:
        for pos, part in enumerate([item.strip() for item in str(col).split(":") if item.strip()]):
            segments_by_pos.setdefault(pos, set()).add(part)
    segments = []
    for pos in sorted(segments_by_pos.keys()):
        values = sorted(segments_by_pos[pos])
        role = _infer_segment_role(pos, values)
        segments.append({
            "position": pos, "role": role,
            "label": HISTORY_FILTER_LABELS.get(role, role),
            "values": values, "count": len(values),
            "filterable": role in {"product_category", "metric_name", "caliber", "region_name"},
        })
    date_range = ""
    if not date_series.empty:
        date_range = f"{date_series.iloc[0].strftime('%Y-%m')} ~ {date_series.iloc[-1].strftime('%Y-%m')}"
    return {
        "sheet_name": normalized_sheet_name,
        "raw_sheet_name": sheet_name,
        "header_row_index": header_row_index,
        "row_count": int(len(raw)),
        "column_count": max(len(headers) - 1, 0),
        "data_row_count": int(len(date_series)),
        "date_range": date_range,
        "segments": _json_safe(segments),
    }


# ── 数据源配置 ────────────────────────────────────────────────────────────────
def get_market_insight_source_config_public() -> dict[str, str | None]:
    config = get_market_insight_source_config()
    excel_path = str(config.get("excel_path") or "").strip()
    path_obj = Path(excel_path) if excel_path else None
    return {
        "excel_path": excel_path,
        "last_synced_at": path_obj.stat().st_mtime if path_obj and path_obj.exists() else None,
    }


# ── 查询辅助 ──────────────────────────────────────────────────────────────────
from .history_table_sync import REGION_SCOPE_COUNTRIES, REGION_SCOPE_PROVINCES, _infer_region_scope


def _get_default_filter_selection(sheet_name: str, field: str, options: list[str]) -> list[str]:
    if not options:
        return []
    preferred_map = {
        "商务部": {"product_category": "牛肉", "metric_name": "到港数量", "caliber": "当期值"},
        "汇易网": {"metric_name": "进口数量", "region_scope": "country"},
        "海关总署": {"metric_name": "进口数量"},
        "巴西海关": {"metric_name": "出口数量"},
    }
    preferred = preferred_map.get(sheet_name, {}).get(field)
    return [preferred] if preferred and preferred in options else [options[0]]


def _pick_exact_history_column(
    columns: list[str], metric_name: str, region_name: str | None = None, caliber: str = "当月值"
) -> str | None:
    matches: list[str] = []
    for col in columns:
        try:
            parsed = _parse_huiyi_field(col)
        except ValueError:
            continue
        if parsed.get("metric_name") != metric_name:
            continue
        if parsed.get("caliber") != caliber:
            continue
        if region_name is not None and parsed.get("region_name") != region_name:
            continue
        matches.append(col)
    return matches[0] if matches else None


# ── SQLite 路径下的预测计算入口（长表版）──────────────────────────────────────
def _calculate_market_insight_from_sqlite(
    horizon: int,
    model_mode: str,
    history_window: int,
    target_month: str | None,
    backcast_targets: list[str] | None,
    seasonal_period: int,
    seasonal_model: str,
    selected_feature_columns: list[str] | None = None,
    enabled_models: list[str] | None = None,
    country_models: dict[str, Any] | None = None,
    model_params: dict[str, Any] | None = None,
    progress_callback: Callable[[int, int, str], None] | None = None,
) -> dict[str, Any]:
    db_path = _get_market_insight_db_path()
    if not db_path.exists():
        raise ValueError("SQLite 数据库不存在")

    with sqlite3.connect(db_path, timeout=30) as conn:
        count = conn.execute("SELECT COUNT(*) FROM market_import_monthly").fetchone()[0]
        if count == 0:
            raise ValueError("SQLite 数据不足，无法生成行情分析结果")
    target_col = get_market_insight_runtime_config().get("target_col", "total_import")
    from .training_feature_plan import build_preset_training_dataset

    monthly_df, resolved_feature_columns, training_plan = build_preset_training_dataset(
        selected_feature_columns=selected_feature_columns,
        target_col=target_col,
    )
    monthly_df = monthly_df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)

    runtime_config = get_market_insight_runtime_config()
    runtime_config["selected_feature_columns"] = list(resolved_feature_columns)
    available_target_months = monthly_df["date"].dropna().dt.strftime("%Y-%m").tolist()
    next_target_month = (
        (monthly_df["date"].dropna().max() + pd.offsets.MonthEnd(1)).strftime("%Y-%m")
        if not monthly_df["date"].dropna().empty
        else None
    )
    max_horizon = max(runtime_config.get("available_horizons", DEFAULT_RUNTIME_CONFIG["available_horizons"]))

    def _is_valid_target_month(month_text: str) -> bool:
        if month_text in available_target_months:
            return True
        if next_target_month and month_text == next_target_month:
            return True
        latest_period = (
            monthly_df["date"].dropna().max().to_period("M") if not monthly_df["date"].dropna().empty else None
        )
        target_period = pd.Period(month_text, freq="M") if month_text else None
        if latest_period is None or target_period is None:
            return False
        return latest_period - 12 <= target_period <= latest_period + max_horizon

    if target_month and not _is_valid_target_month(target_month):
        raise ValueError(f"目标月份不在可选范围内：{target_month}")
    monthly_df["year_month"] = monthly_df["date"].dt.to_period("M")
    country_cols = [
        col for col in (
            "brazil", "argentina", "uruguay", "usa", "australia", "new_zealand",
            "huiyi_country_玻利维亚", "huiyi_country_智利",
        )
        if col in monthly_df.columns
    ]
    monthly_df["country_sum"] = (
        monthly_df[country_cols].sum(axis=1, min_count=1) if country_cols else pd.Series(np.nan, index=monthly_df.index)
    )
    if "other_countries" not in monthly_df.columns:
        monthly_df["other_countries"] = monthly_df["total_import"] - monthly_df["country_sum"]
        monthly_df.loc[monthly_df["other_countries"] < 0, "other_countries"] = 0
    monthly_df["shipment_gap"] = np.nan
    monthly_df["arrive_gap"] = np.nan
    monthly_df["month_num"] = monthly_df["date"].dt.month
    used_columns = [target_col] + [
        c for c in monthly_df.columns
        if c not in ("date", "year_month", "country_sum", "other_countries", "shipment_gap", "arrive_gap", "month_num")
    ]
    unused_columns: list[str] = []
    ranked_unused = pd.DataFrame(columns=["field_name", "relevance_score", "data_quality"])
    quality = summarize_data_quality(monthly_df.assign(is_month_end=True), monthly_df)
    source_config = get_market_insight_source_config()
    source_config["training_feature_plan"] = training_plan
    runtime_config["seasonal_period"] = seasonal_period
    runtime_config["seasonal_model"] = seasonal_model
    return _build_market_insight_result(
        monthly_df=monthly_df,
        used_columns=used_columns,
        unused_columns=unused_columns,
        ranked_unused=ranked_unused,
        history_window=history_window,
        horizon=horizon,
        model_mode=model_mode,
        target_month=target_month,
        backcast_targets=backcast_targets,
        seasonal_period=seasonal_period,
        seasonal_model=seasonal_model,
        source_config=source_config,
        quality=quality,
        enabled_models=enabled_models,
        country_models=country_models,
        model_params=model_params,
        progress_callback=progress_callback,
    )


# ── 兼容函数：长表 → 宽表 DataFrame ────────────────────────────────────────
def _read_history_table_from_sqlite(sheet_name: str) -> pd.DataFrame:
    sheet_name = _normalize_sheet_name(sheet_name)
    source = SOURCE_TABLES.get(sheet_name)
    if not source:
        raise ValueError(f"不支持的数据源：{sheet_name}")

    db_path = _get_market_insight_db_path()
    if not db_path.exists():
        raise FileNotFoundError(f"SQLite 数据库不存在：{db_path}")

    with sqlite3.connect(db_path, timeout=30) as conn:
        try:
            conn.execute("SELECT 1 FROM market_import_monthly LIMIT 1")
        except sqlite3.OperationalError:
            return pd.DataFrame()

        rows = conn.execute(
            """SELECT date, field_name, value
            FROM market_import_monthly
            WHERE source = ? AND field_name IS NOT NULL AND field_name != ''
            ORDER BY date""",
            [source],
        ).fetchall()

    if not rows:
        return pd.DataFrame()

    long_df = pd.DataFrame(rows, columns=["date", "field_name", "value"])
    long_df = long_df.drop_duplicates(subset=["date", "field_name"], keep="last")
    wide_df = long_df.pivot(index="date", columns="field_name", values="value").reset_index()
    wide_df.columns.name = None
    wide_df = wide_df.sort_values("date").reset_index(drop=True)
    return wide_df


def get_brazil_export_timeseries() -> dict[str, Any]:
    db_path = _get_market_insight_db_path()
    if not db_path.exists():
        return {"dates": [], "quantity": [], "price": [], "unit_quantity": "千吨", "unit_price": "美元/吨"}

    with sqlite3.connect(db_path, timeout=30) as conn:
        rows = conn.execute(
            """SELECT date, metric_name, value, unit
            FROM market_import_monthly
            WHERE source = 'brazil_customs'
            ORDER BY date""",
        ).fetchall()

    if not rows:
        return {"dates": [], "quantity": [], "price": [], "unit_quantity": "千吨", "unit_price": "美元/吨"}

    quantity_map: dict[str, float] = {}
    price_map: dict[str, float] = {}
    unit_quantity = "千吨"
    unit_price = "美元/吨"
    for date, metric, value, unit in rows:
        if metric == "出口数量":
            quantity_map[date] = value
            if unit:
                unit_quantity = unit
        elif metric == "出口单价":
            price_map[date] = value
            if unit:
                unit_price = unit

    all_dates = sorted(set(quantity_map.keys()) | set(price_map.keys()))
    dates_fmt = [d[:7] if len(d) >= 7 else d for d in all_dates]
    quantity = [quantity_map.get(d) for d in all_dates]
    price = [price_map.get(d) for d in all_dates]

    return {
        "dates": dates_fmt, "quantity": quantity, "price": price,
        "unit_quantity": unit_quantity, "unit_price": unit_price,
    }
