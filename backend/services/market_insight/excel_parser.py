"""
Excel 文件解析：读取 iFind 原始数据、构建数据集、列名映射
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def read_ifind_raw(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"数据文件不存在：{path}")
    return pd.read_excel(path, header=None)


def build_dataset(raw: pd.DataFrame) -> pd.DataFrame:
    headers = raw.iloc[1].tolist()
    df = raw.iloc[4:].copy().reset_index(drop=True)
    df.columns = headers
    date_col = df.columns[0]
    df = df.rename(columns={date_col: "date"})
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"]).copy()
    df = df.loc[:, ~pd.Index(df.columns).duplicated()].copy()
    for col in df.columns:
        if col != "date":
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df["day"] = df["date"].dt.day
    df["year_month"] = df["date"].dt.to_period("M")
    df["is_month_end"] = df["date"].dt.is_month_end
    return df.sort_values("date").reset_index(drop=True)


def pick_columns(df: pd.DataFrame) -> dict[str, str]:
    columns = list(df.columns)

    def by_keyword(*parts: str) -> str | None:
        for col in columns:
            if not isinstance(col, str):
                continue
            if all(part in col for part in parts):
                return col
        return None

    mapping = {
        "total_import": by_keyword("进口数量", "当月值"),
        "arrive_actual": by_keyword("到港数量", "当期值", "合计"),
        "arrive_forecast_current": by_keyword("到港数量", "当月值", "合计"),
        "arrive_forecast_next": by_keyword("到港数量", "下月预报", "合计"),
        "arrive_forecast_phase_next": by_keyword("到港数量", "下期预报", "合计"),
        "import_yoy": by_keyword("进口数量", "当月同比"),
        "frozen_import_total": by_keyword("冻牛肉", "进口数量", "合计", "当月值"),
        "frozen_import_amount": by_keyword("冻牛肉", "进口金额", "合计", "当月值"),
        "frozen_import_price": by_keyword("冻牛肉", "进口均价", "当月值"),
        "shipment_actual_total": by_keyword("装船数量", "当期值", "合计"),
        "shipment_forecast_current_total": by_keyword("装船数量", "当月值", "合计"),
        "shipment_forecast_next_total": by_keyword("装船数量", "下月预报", "合计"),
        "argentina": by_keyword("阿根廷", "当月值"),
        "brazil": by_keyword("巴西", "当月值"),
        "uruguay": by_keyword("乌拉圭", "当月值"),
        "usa": by_keyword("美国", "当月值"),
        "australia": by_keyword("澳大利亚", "当月值"),
        "new_zealand": by_keyword("新西兰", "当月值"),
    }
    return {k: v for k, v in mapping.items() if v is not None}


def get_used_excel_columns(mapping: dict[str, str]) -> list[str]:
    ordered_keys = [
        "total_import",
        "arrive_actual",
        "arrive_forecast_current",
        "arrive_forecast_next",
        "arrive_forecast_phase_next",
        "import_yoy",
        "frozen_import_total",
        "frozen_import_amount",
        "frozen_import_price",
        "shipment_actual_total",
        "shipment_forecast_current_total",
        "shipment_forecast_next_total",
        "argentina",
        "brazil",
        "uruguay",
        "usa",
        "australia",
        "new_zealand",
    ]
    return [mapping[k] for k in ordered_keys if k in mapping]


def get_unused_excel_columns(raw: pd.DataFrame, used_columns: list[str]) -> list[str]:
    headers = raw.iloc[1].tolist()
    cols = [c for c in headers if isinstance(c, str) and c != "指标名称"]
    return [c for c in cols if c not in used_columns]


def rank_unused_columns(unused_columns: list[str]) -> pd.DataFrame:
    rows = []
    for col in unused_columns:
        if any(
            k in col
            for k in ["装船数量", "进口均价", "进口金额", "同比", "下期预报:合计", "合计:当月值", "合计:累计值"]
        ):
            level = "高价值"
            reason = "可扩展为价格传导、装船-到港-进口链路或趋势增强因子"
        elif any(
            k in col
            for k in [
                "华北区",
                "东北区",
                "华东区",
                "中南区",
                "西南区",
                "西北区",
                "待确定",
                "下月预报",
                "当月值(当月预报)",
            ]
        ):
            level = "中价值"
            reason = "可扩展区域结构、预报修正与月中滚动跟踪"
        else:
            level = "低价值"
            reason = "当前对总量基准预测贡献预期较低，可后续再评估"
        rows.append({"unused_column": col, "value_level": level, "reason": reason})
    priority_order = {"高价值": 1, "中价值": 2, "低价值": 3}
    return (
        pd.DataFrame(rows)
        .sort_values(
            by=["value_level", "unused_column"], key=lambda s: s.map(priority_order) if s.name == "value_level" else s
        )
        .reset_index(drop=True)
    )


def prepare_monthly_dataset(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    month_end = df[df["is_month_end"]].copy()
    keep_cols = ["date", "year_month"] + list(mapping.values())
    month_end = month_end[keep_cols].copy()
    month_end = month_end.rename(columns={v: k for k, v in mapping.items()})
    country_cols = [
        c for c in ["argentina", "brazil", "uruguay", "usa", "australia", "new_zealand"] if c in month_end.columns
    ]
    if country_cols:
        month_end["country_sum"] = month_end[country_cols].sum(axis=1, min_count=1)
        if "total_import" in month_end.columns:
            month_end["other_countries"] = month_end["total_import"] - month_end["country_sum"]
            month_end.loc[month_end["other_countries"] < 0, "other_countries"] = 0
        else:
            month_end["other_countries"] = np.nan
    else:
        month_end["country_sum"] = np.nan
        month_end["other_countries"] = np.nan
    if "shipment_forecast_current_total" in month_end.columns:
        month_end["shipment_gap"] = month_end["shipment_forecast_current_total"] - month_end.get(
            "shipment_actual_total", np.nan
        )
    else:
        month_end["shipment_gap"] = np.nan
    if "arrive_forecast_current" in month_end.columns:
        month_end["arrive_gap"] = month_end["arrive_forecast_current"] - month_end.get("arrive_actual", np.nan)
    else:
        month_end["arrive_gap"] = np.nan
    month_end["month_num"] = month_end["date"].dt.month
    return month_end.sort_values("date").reset_index(drop=True)


def summarize_data_quality(full_df: pd.DataFrame, monthly_df: pd.DataFrame) -> dict[str, object]:
    numeric_cols = [c for c in monthly_df.columns if c not in ["date", "year_month"]]
    return {
        "raw_start": str(full_df["date"].min().date()),
        "raw_end": str(full_df["date"].max().date()),
        "raw_rows": int(len(full_df)),
        "month_end_rows": int(len(monthly_df)),
        "mid_month_rows": int((~full_df["is_month_end"]).sum()),
        "month_end_start": str(monthly_df["date"].min().date()) if len(monthly_df) else None,
        "month_end_end": str(monthly_df["date"].max().date()) if len(monthly_df) else None,
        "missing_by_column": {c: int(monthly_df[c].isna().sum()) for c in numeric_cols},
    }
