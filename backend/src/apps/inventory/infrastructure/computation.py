"""库存分析计算模块（从 legacy routers/system/inventory.py 迁移）

保留原有计算逻辑，仅供 DDD inventory/api/controllers.py 调用。
包含：规模分析、结构分析、区位分析的核心计算函数。
"""

import logging
import re as _re
import threading
from datetime import datetime, timedelta
from typing import Any

import pandas as pd

from backend.services.computation.inventory_data_computation import (
    AGE_RANGES,
    FIELD_MAPPING,
    InventoryDataLoader,
    TransactionDataTransformer,
    calculate_inventory_by_age_ranges,
    get_inventory_summary,
)
from backend.services.computation.inventory_data_show import (
    calculate_daily_inventory_metrics,
    get_customer_inventory_by_date,
    get_inventory_dual_axis_data,
    get_inventory_snapshot_by_date,
    get_weighted_age_range_data_show,
    inventory_categorized_summary,
    inventory_turnover_data_show,
)

logger = logging.getLogger(__name__)


# ── 合并数据懒加载 ────────────────────────────────────────────────────────────────
_combined_df = None
_combined_df_lock = threading.Lock()


def get_combined_df():
    """获取合并数据（线程安全懒加载）"""
    global _combined_df
    if _combined_df is not None:
        return _combined_df
    with _combined_df_lock:
        if _combined_df is None:
            try:
                loader = InventoryDataLoader()
                raw_df = loader.load_data()
                transformer = TransactionDataTransformer()
                _combined_df = transformer.combine_transaction_data(raw_df)
                logger.warning(f"[OK] 成功加载库存数据: {len(_combined_df)} 条记录")
            except Exception as e:
                logger.error(f"[FAIL] 加载库存数据失败: {e}")
                _combined_df = pd.DataFrame()
    return _combined_df


# ── 日期解析 ──────────────────────────────────────────────────────────────────────
_DATE_RE = _re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse_date_range(start_date=None, end_date=None, default_days=90):
    """
    解析日期范围参数，防御无效输入。
    无效情况均回退到默认范围（今天 - default_days → 今天）。
    """

    def _is_valid_date(val: Any) -> bool:
        if not val or not isinstance(val, str):
            return False
        stripped = val.strip()
        if not stripped or stripped.lower() in ("undefined", "null", "none"):
            return False
        return bool(_DATE_RE.match(stripped))

    s, e = start_date, end_date
    if not _is_valid_date(s) or not _is_valid_date(e):
        today = datetime.now()
        end_default = today.strftime("%Y-%m-%d")
        start_default = (today - timedelta(days=default_days)).strftime("%Y-%m-%d")
        return start_default, end_default
    return s.strip(), e.strip()


# ── 核心计算函数 ──────────────────────────────────────────────────────────────────


def compute_inventory_scale(start_date: str, end_date: str, data_type: str = "weight"):
    date_text = f"{start_date} 至 {end_date}"
    daily_list = calculate_daily_inventory_metrics(start_date, end_date) or []
    end_str = pd.to_datetime(end_date).strftime("%Y-%m-%d")
    target_metrics = next(
        (m for m in daily_list if m.get("日期") == end_str),
        {
            "库存数量(吨)": 0.0,
            "库存金额(元)": 0.0,
            "入库数量(吨)": 0.0,
            "出库数量(吨)": 0.0,
            "qoq_weight": 0.0,
            "yoy_weight": 0.0,
        },
    )
    title_mapping = {
        "库存数量": "库存数量(吨)",
        "库存金额": "库存金额(元)",
        "入库数量": "入库数量(吨)",
        "出库数量": "出库数量(吨)",
    }
    metric_field = {
        "库存数量": "库存数量(吨)",
        "库存金额": "库存金额(元)",
        "入库数量": "入库数量(吨)",
        "出库数量": "出库数量(吨)",
    }
    cards = []
    for cfg in [
        {"title": "库存数量", "unit": "吨"},
        {"title": "库存金额", "unit": "元"},
        {"title": "入库数量", "unit": "吨"},
        {"title": "出库数量", "unit": "吨"},
    ]:
        key = title_mapping[cfg["title"]]
        raw = target_metrics.get(key, 0.0)
        mini = [max(0, float(item.get(metric_field[cfg["title"]], 0.0) or 0)) for item in daily_list]
        mini = mini[-20:] if len(mini) >= 20 else mini
        cards.append(
            {
                "title": cfg["title"],
                "time": date_text,
                "value": f"{raw:,.0f}",
                "qoq": f"{target_metrics.get('qoq_weight', 0.0):.2f}",
                "yoy": f"{target_metrics.get('yoy_weight', 0.0):.2f}",
                "unit": cfg["unit"],
                "miniChartData": mini,
            }
        )
    try:
        left_data, right_data = get_inventory_dual_axis_data(
            start_date=start_date, end_date=end_date, initial_quantity=0.0, initial_amount=0.0, group_by_columns=None
        )
        left_data = left_data if isinstance(left_data, list) else []
        right_data = right_data if isinstance(right_data, list) else []
    except Exception as _exc:
        logger.exception("Suppressed error in computation")
        left_data, right_data = [], []
    current_capital = target_metrics.get("库存金额(元)", 0.0)
    warning_line = 2000.0
    gauge_percent = min(current_capital / warning_line if warning_line > 0 else 0, 1.0)
    loader = InventoryDataLoader()
    raw_df = loader.load_data()
    trans = TransactionDataTransformer()
    combined_df = trans.combine_transaction_data(raw_df)
    tf = "weight" if data_type == "weight" else "total_rmb_value"
    try:
        daily_summary = get_inventory_summary(
            combined_df=combined_df,
            target_field=tf,
            start_date=start_date,
            end_date=end_date,
            initial_inventory=0.0,
            group_by_columns=None,
        )
    except Exception as _exc:
        logger.exception("Suppressed error in computation")
        daily_summary = pd.DataFrame()
    in_out_trend_data = []
    if not daily_summary.empty:
        for _, row in daily_summary.iterrows():
            dt = (
                row["operation_date"].strftime("%Y-%m-%d")
                if isinstance(row["operation_date"], pd.Timestamp)
                else row["operation_date"]
            )
            in_out_trend_data.append(
                {"日期": dt, "type": "入库", "value": round(float(row.get("daily_inbound", 0) or 0), 2)}
            )
            in_out_trend_data.append(
                {"日期": dt, "type": "出库", "value": round(float(row.get("daily_outbound", 0) or 0), 2)}
            )
        in_out_trend_data.sort(key=lambda x: x["日期"])
    return {
        "cards": cards,
        "dualAxesData": [left_data, right_data],
        "gaugePercent": gauge_percent,
        "gaugeText": f"¥ {current_capital:,.0f}",
        "inOutTrendData": in_out_trend_data,
    }


def compute_inventory_structure(
    start_date,
    end_date,
    data_type="weight",
    pie_filter="品类",
    column_filter="客户",
    selected_series="全部",
    turnover_filter="品类",
    age_trend_filter="业务类型",
):
    combined_df = get_combined_df()
    target_field = "weight" if data_type == "weight" else "total_rmb_value"
    end_str = pd.to_datetime(end_date).strftime("%Y-%m-%d")
    pie_group_col = FIELD_MAPPING.get_en(pie_filter, "category")
    try:
        pie_df = get_inventory_snapshot_by_date(
            target_date=end_str, target_field=target_field, group_by_columns=[pie_group_col], series=selected_series
        )
        if (
            isinstance(pie_df, pd.DataFrame)
            and not pie_df.empty
            and pie_group_col in pie_df.columns
            and "actual_net_inventory" in pie_df.columns
        ):
            valid = pie_df[(pie_df["actual_net_inventory"] > 0) & pie_df["actual_net_inventory"].notna()][
                [pie_group_col, "actual_net_inventory"]
            ]
            valid["actual_net_inventory"] = valid["actual_net_inventory"].round(2)
            pie_data = valid.to_dict("records")
        else:
            pie_data = []
    except Exception as _exc:
        logger.exception("Suppressed error in computation")
        pie_data = []
    column_col = FIELD_MAPPING.get_en(column_filter, "customer")
    try:
        column_result = get_customer_inventory_by_date(
            end_date=end_str, target_field=target_field, group_by_columns=column_col
        )
        column_data = (
            [x for x in column_result if isinstance(x, dict) and (x.get("库存数量") or 0) > 0]
            if isinstance(column_result, list)
            else []
        )
        for item in column_data:
            if "库存数量" in item:
                item["inventory_quantity"] = item.pop("库存数量")
    except Exception as _exc:
        logger.exception("Suppressed error in computation")
        column_data = []
    turnover_total_data = inventory_turnover_data_show(group_by_columns=None, start_date=start_date, end_date=end_date)
    if turnover_total_data:
        turnover_total_data = sorted(turnover_total_data, key=lambda x: x.get("operation_date", ""))
    turnover_days_value = "0"
    if turnover_total_data:
        last_row = turnover_total_data[-1]
        turnover_days_value = str(round(float(last_row.get("库存周转天数_平均库存", 0) or 0)))
    group_col = FIELD_MAPPING.get_en(turnover_filter, "category")
    turnover_detail_data = inventory_turnover_data_show(
        group_by_columns=[group_col], start_date=start_date, end_date=end_date
    )
    turnover_detail_data = turnover_detail_data if isinstance(turnover_detail_data, list) else []
    series_col = FIELD_MAPPING.get_en(age_trend_filter, "type_of_Business")
    series_options = ["全部"]
    if series_col in combined_df.columns:
        series_options.extend(combined_df[series_col].drop_duplicates().astype(str).tolist())
    weighted_age_tabs = []
    for series in series_options:
        try:
            tab_df = get_weighted_age_range_data_show(
                combined_df=combined_df,
                start_date=start_date,
                end_date=end_date,
                target_field="weight",
                group_by_columns=[series_col],
                series=series,
            )
            tab_data = tab_df.to_dict("records") if isinstance(tab_df, pd.DataFrame) and not tab_df.empty else []
        except Exception as _exc:
            logger.exception("Suppressed error in computation")
            tab_data = []
        weighted_age_tabs.append({"label": series, "key": series, "data": tab_data})
    try:
        df = calculate_inventory_by_age_ranges(
            combined_df=combined_df,
            start_date=start_date,
            end_date=end_date,
            target_field="weight",
            initial_inventory=0.0,
            group_by_columns=[series_col] if series_col else None,
        )
        if df.empty:
            slow_moving_data = []
        else:
            if "operation_date" not in df.columns and "统计日期" in df.columns:
                df = df.rename(columns={"统计日期": "operation_date"})
            age_cols = [f"库存_{r.name}" for r in AGE_RANGES if f"库存_{r.name}" in df.columns]
            if not age_cols:
                slow_moving_data = []
            else:
                id_cols = ["operation_date"] + ([series_col] if series_col and series_col in df.columns else [])
                chart_df = df.melt(id_vars=id_cols, value_vars=age_cols, var_name="age_range", value_name="value")
                chart_df["age_range"] = chart_df["age_range"].str.replace("库存_", "", regex=False)
                chart_df["value"] = chart_df["value"].round(2)
                chart_df["operation_date"] = pd.to_datetime(chart_df["operation_date"], errors="coerce")
                chart_df = chart_df.sort_values("operation_date", ascending=False)
                chart_df["operation_date"] = chart_df["operation_date"].dt.strftime("%Y-%m-%d")
                slow_moving_data = chart_df.to_dict("records")
    except Exception as _exc:
        logger.exception("Suppressed error in computation")
        slow_moving_data = []
    return {
        "pieData": pie_data,
        "pieColorField": pie_group_col,
        "columnData": column_data,
        "columnXField": column_col,
        "turnoverTotalData": turnover_total_data,
        "turnoverDaysValue": turnover_days_value,
        "turnoverDetailData": turnover_detail_data,
        "turnoverDetailSeriesField": group_col,
        "weightedAgeTabs": weighted_age_tabs,
        "slowMovingData": slow_moving_data,
        "seriesOptions": series_options,
    }


def compute_inventory_location(start_date, end_date, data_type="weight", filter_col="port"):
    combined_df = get_combined_df()
    target_field = "weight" if data_type == "weight" else "total_rmb_value"
    if filter_col not in combined_df.columns:
        filter_col = "port"
    try:
        result = inventory_categorized_summary(
            group_by_columns=[filter_col], target_field=target_field, start_date=start_date, end_date=end_date
        )
        chart_df = (
            result[0]
            if isinstance(result, tuple) and result
            else (result if isinstance(result, pd.DataFrame) else pd.DataFrame())
        )
        if not isinstance(chart_df, pd.DataFrame) or chart_df.empty:
            return {"chartData": []}
        if "日期" in chart_df.columns:
            chart_df = chart_df.rename(columns={"日期": "operation_date"})
        if "实际净库存" in chart_df.columns:
            chart_df = chart_df.rename(columns={"实际净库存": "actual_net_inventory"})
        chart_df["operation_date"] = pd.to_datetime(chart_df["operation_date"], errors="coerce")
        chart_df = chart_df.sort_values("operation_date", ascending=False).reset_index(drop=True)
        group_cols = [c for c in chart_df.columns if c not in ("operation_date", "actual_net_inventory")]
        chart_data = []
        for _, row in chart_df.iterrows():
            date_str = (
                row["operation_date"].strftime("%Y-%m-%d")
                if isinstance(row["operation_date"], pd.Timestamp)
                else str(row["operation_date"])
            )
            type_val = " | ".join(str(row[c]) for c in group_cols if pd.notna(row.get(c))) or "总计"
            chart_data.append(
                {
                    "x": round(float(row["actual_net_inventory"]), 2)
                    if pd.notna(row.get("actual_net_inventory"))
                    else 0.0,
                    "date": date_str,
                    "type": type_val,
                }
            )
        chart_data.sort(key=lambda x: x["date"], reverse=True)
        return {"chartData": chart_data}
    except Exception as e:
        logger.error(f"[FAIL] 计算库存区位数据失败: {e}", exc_info=True)
        return {"chartData": []}
