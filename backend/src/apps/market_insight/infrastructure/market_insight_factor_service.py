"""
行情洞察 - 因子分析服务
基于 Prince 库实现 PCA / FAMD 分析
"""

from __future__ import annotations

import logging
from typing import Any, Literal

import pandas as pd
import prince

logger = logging.getLogger(__name__)

from backend.src.apps.market_insight.infrastructure.data_sources.available_columns import (
    get_col_key_to_field_map,
)
from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
    _infer_region_scope,
    _read_history_table_from_sqlite,
)
from backend.src.apps.market_insight.infrastructure.data_sources.history_table_parse import (
    METRIC_KEYWORDS,
    _parse_history_field_name,
)
from backend.src.apps.market_insight.infrastructure.data_sources.history_table_pivot import (
    SOURCE_TABLES,
)

# 指标显示名称映射
INDICATOR_DISPLAY_NAMES = {
    "到港数量": "到港量",
    "装船数量": "装船量",
    "进口数量": "进口量",
    "进口金额": "进口金额",
    "进口均价": "进口均价",
}


def get_available_indicators() -> list[dict[str, str]]:
    """
    动态发现可分析的指标列表
    自动遍历数据库中所有数据源（汇易网、商务部、海关总署等），返回可分析的数值型指标
    """
    indicators = []
    seen = set()

    # 从 SOURCE_TABLES 获取所有支持的 sheet 名称
    sheet_names = [k for k in SOURCE_TABLES if k != "Sheet1"]

    for sheet_name in sheet_names:
        try:
            df = _read_history_table_from_sqlite(sheet_name)
        except Exception as _exc:
            logger.exception("Suppressed error in market_insight_factor_service")
            continue

        for col in df.columns:
            if col == "date":
                continue
            if col in seen:
                continue

            try:
                parsed = _parse_history_field_name(sheet_name, col)
            except ValueError:
                continue

            # 只保留核心数值指标
            metric_name = parsed.get("metric_name", "")
            if metric_name not in METRIC_KEYWORDS:
                continue

            # 排除同比等派生指标（用于分析意义不大）
            # 同比可能出现在 caliber（汇易网）或 region_name（商务部、海关总署）任一字段
            caliber = parsed.get("caliber", "")
            region_name = parsed.get("region_name", "")
            if "同比" in caliber or "同比" in region_name:
                continue

            display_name = INDICATOR_DISPLAY_NAMES.get(metric_name, metric_name)
            region = parsed.get("region_name", "合计")

            # 构造唯一标识
            indicator_key = f"{sheet_name}:{col}"
            seen.add(indicator_key)

            # 显示标签：指标名 + 地区（如果不是合计）
            if region != "合计":
                label = f"{display_name}({region})"
            else:
                label = display_name

            indicators.append(
                {
                    "value": col,  # 原始列名，作为 API 参数
                    "label": label,  # 显示名称
                    "source": sheet_name,  # 数据来源
                    "metric_name": metric_name,
                    "region": region,
                }
            )

    return indicators


def load_analysis_data(columns: list[str], history_window: int = 36) -> pd.DataFrame:
    """
    从 SQLite 加载指定指标的历史数据。

    支持英文 col_key 和中文 field_name 两种格式的列名。

    Args:
        columns: 列名列表（英文 col_key 或中文 field_name）
        history_window: 历史窗口月数

    Returns:
        DataFrame，包含 date 列和指定的指标列（缺失值填充为 0）
    """
    col_fields = _resolve_columns_to_fields(columns)
    return _load_data_from_long_table(col_fields, history_window, fillna=True)


def _translate_result_variables(result: dict[str, Any]) -> None:
    """将分析结果中所有英文 col_key 替换为中文标签（就地修改）。"""
    key_map = get_col_key_to_field_map()
    label_map: dict[str, str] = {}
    for ck, fields in key_map.items():
        metric = fields.get("metric_name", "")
        label = INDICATOR_DISPLAY_NAMES.get(metric, metric)
        region = fields.get("region_name", "")
        caliber = fields.get("caliber", "")
        if caliber and caliber != "当月值":
            label += f"({caliber})"
        if region and region != "合计":
            label += f"({region})"
        label_map[ck] = label

    if "variables" in result:
        result["variables"] = [label_map.get(v, v) for v in result["variables"]]

    for field in ("loadings", "columnCoordinates", "variableContributions"):
        if field in result:
            for item in result[field]:
                item["variable"] = label_map.get(item["variable"], item["variable"])

    if "biplot" in result and result["biplot"]:
        for arrow in result["biplot"].get("columnArrows", []):
            arrow["variable"] = label_map.get(arrow["variable"], arrow["variable"])


def run_pca_analysis(
    df: pd.DataFrame,
    variables: list[str],
    n_components: int | None = None,
) -> dict[str, Any]:
    """执行 PCA 分析"""
    # 确保只使用存在的列
    valid_vars = [v for v in variables if v in df.columns]
    if not valid_vars:
        raise ValueError("选定变量无有效数据")

    X = df[valid_vars].fillna(0)
    if X.empty or X.shape[0] < 2:
        raise ValueError("数据量不足，无法进行因子分析")

    # 自动确定成分数
    max_components = min(len(valid_vars), X.shape[0] - 1)
    if n_components is None:
        n_components = max_components
    else:
        n_components = min(n_components, max_components)

    pca = prince.PCA(
        n_components=n_components,
        rescale_with_mean=True,
        rescale_with_std=True,
    )
    pca = pca.fit(X)

    # [OK] 使用实际存在的 API（已验证）
    eigenvalues = pca.eigenvalues_
    variance_pct = pca.percentage_of_variance_
    cumulative_pct = pca.cumulative_percentage_of_variance_

    eigenvalue_rows = []
    for i in range(n_components):
        eigenvalue_rows.append(
            {
                "component": i,
                "eigenvalue": float(eigenvalues[i]),
                "variance_pct": float(variance_pct[i]),
                "cumulative_pct": float(cumulative_pct[i]),
            }
        )

    # 载荷矩阵
    loadings_df = pca.column_correlations
    loading_rows = []
    for var in loadings_df.index:
        for comp in loadings_df.columns:
            loading_rows.append(
                {
                    "variable": var,
                    "component": int(comp),
                    "loading": float(loadings_df.loc[var, comp]),
                    "squared_loading": float(loadings_df.loc[var, comp] ** 2),
                }
            )

    # 行坐标（因子得分）
    row_coords = pca.row_coordinates(X)
    row_rows = []
    # 修复：确保 date 列是 datetime 类型后再使用 .dt 访问器
    if not pd.api.types.is_datetime64_any_dtype(df["date"]):
        dates = pd.to_datetime(df["date"]).dt.strftime("%Y-%m").tolist()
    else:
        dates = df["date"].dt.strftime("%Y-%m").tolist()
    for idx, date_str in enumerate(dates):
        if idx < len(row_coords):
            for comp in row_coords.columns:
                row_rows.append(
                    {
                        "date": date_str,
                        "component": int(comp),
                        "coordinate": float(row_coords.iloc[idx, comp]),
                    }
                )

    # 列坐标
    col_coords = pca.column_coordinates_
    col_rows = []
    for var in col_coords.index:
        for comp in col_coords.columns:
            col_rows.append(
                {
                    "variable": var,
                    "component": int(comp),
                    "coordinate": float(col_coords.loc[var, comp]),
                }
            )

    # 变量贡献度
    contributions = pca.column_contributions_
    contrib_rows = []
    for var in contributions.index:
        for comp in contributions.columns:
            contrib_rows.append(
                {
                    "variable": var,
                    "component": int(comp),
                    "contribution": float(contributions.loc[var, comp]),
                }
            )

    # 双标图数据
    biplot = _build_biplot_data(row_coords, col_coords, dates)

    # 因子得分时间序列
    factor_series = []
    for comp in row_coords.columns:
        factor_series.append(
            {
                "component": int(comp),
                "component_label": f"PC{comp + 1}",
                "dates": [r["date"] for r in row_rows if r["component"] == comp],
                "values": [r["coordinate"] for r in row_rows if r["component"] == comp],
            }
        )

    # 因子命名建议
    naming = _generate_naming_suggestions(loadings_df)

    result = {
        "method": "pca",
        "variables": valid_vars,
        "n_components": n_components,
        "n_observations": len(X),
        "eigenvalues": eigenvalue_rows,
        "loadings": loading_rows,
        "rowCoordinates": row_rows,
        "columnCoordinates": col_rows,
        "variableContributions": contrib_rows,
        "biplot": biplot,
        "factorScoreSeries": factor_series,
        "namingSuggestions": naming,
    }
    _translate_result_variables(result)
    return result


def run_famd_analysis(
    df: pd.DataFrame,
    num_variables: list[str],
    cat_variables: list[str],
    n_components: int | None = None,
) -> dict[str, Any]:
    """执行 FAMD 分析"""
    all_vars = num_variables + cat_variables
    valid_vars = [v for v in all_vars if v in df.columns]
    if not valid_vars:
        raise ValueError("选定变量无有效数据")

    X = df[valid_vars].fillna(0).copy()

    # 分类变量转字符串
    for cat in cat_variables:
        if cat in X.columns:
            X[cat] = X[cat].astype(str)

    if X.empty or X.shape[0] < 2:
        raise ValueError("数据量不足，无法进行因子分析")

    max_components = min(len(valid_vars), X.shape[0] - 1)
    if n_components is None:
        n_components = max_components
    else:
        n_components = min(n_components, max_components)

    famd = prince.FAMD(n_components=n_components)
    famd = famd.fit(X)

    # [OK] 使用实际存在的 API
    eigenvalues = famd.eigenvalues_
    variance_pct = famd.percentage_of_variance_
    cumulative_pct = famd.cumulative_percentage_of_variance_

    eigenvalue_rows = []
    for i in range(n_components):
        eigenvalue_rows.append(
            {
                "component": i,
                "eigenvalue": float(eigenvalues[i]),
                "variance_pct": float(variance_pct[i]),
                "cumulative_pct": float(cumulative_pct[i]),
            }
        )

    # 行坐标
    row_coords = famd.row_coordinates(X)
    row_rows = []
    dates = df["date"].dt.strftime("%Y-%m").tolist()
    for idx, date_str in enumerate(dates):
        if idx < len(row_coords):
            for comp in row_coords.columns:
                row_rows.append(
                    {
                        "date": date_str,
                        "component": int(comp),
                        "coordinate": float(row_coords.iloc[idx, comp]),
                    }
                )

    # 列坐标（eta² 相关性）
    col_coords = famd.column_coordinates_
    col_rows = []
    for var in col_coords.index:
        for comp in col_coords.columns:
            col_rows.append(
                {
                    "variable": var,
                    "component": int(comp),
                    "coordinate": float(col_coords.loc[var, comp]),
                }
            )

    # 双标图
    biplot = _build_biplot_data(row_coords, col_coords, dates)

    # 因子得分时间序列
    factor_series = []
    for comp in row_coords.columns:
        factor_series.append(
            {
                "component": int(comp),
                "component_label": f"F{comp + 1}",
                "dates": [r["date"] for r in row_rows if r["component"] == comp],
                "values": [r["coordinate"] for r in row_rows if r["component"] == comp],
            }
        )

    result = {
        "method": "famd",
        "variables": valid_vars,
        "n_components": n_components,
        "n_observations": len(X),
        "eigenvalues": eigenvalue_rows,
        "loadings": [],
        "rowCoordinates": row_rows,
        "columnCoordinates": col_rows,
        "variableContributions": col_rows,
        "biplot": biplot,
        "factorScoreSeries": factor_series,
        "namingSuggestions": [],
    }
    _translate_result_variables(result)
    return result


def _build_biplot_data(
    row_coords: pd.DataFrame,
    col_coords: pd.DataFrame,
    dates: list[str],
) -> dict[str, Any]:
    """构建双标图数据"""
    comp_x, comp_y = 0, 1

    row_points = []
    for idx in range(min(len(row_coords), len(dates))):
        row_points.append(
            {
                "date": dates[idx],
                "x": float(row_coords.iloc[idx, comp_x]),
                "y": float(row_coords.iloc[idx, comp_y]),
                "component_x": comp_x,
                "component_y": comp_y,
            }
        )

    column_arrows = []
    for var in col_coords.index:
        column_arrows.append(
            {
                "variable": var,
                "x": float(col_coords.loc[var, comp_x]),
                "y": float(col_coords.loc[var, comp_y]),
                "component_x": comp_x,
                "component_y": comp_y,
            }
        )

    return {
        "rowPoints": row_points,
        "columnArrows": column_arrows,
    }


def _generate_naming_suggestions(loadings_df: pd.DataFrame, top_n: int = 3) -> list[dict[str, Any]]:
    """基于高载荷变量生成因子命名建议"""
    # 构建 col_key → 中文标签 的映射
    key_map = get_col_key_to_field_map()
    label_map: dict[str, str] = {}
    for ck, fields in key_map.items():
        metric = fields.get("metric_name", "")
        label = INDICATOR_DISPLAY_NAMES.get(metric, metric)
        region = fields.get("region_name", "")
        caliber = fields.get("caliber", "")
        if caliber and caliber != "当月值":
            label += f"({caliber})"
        if region and region != "合计":
            label += f"({region})"
        label_map[ck] = label

    def _translate(var_key: str) -> str:
        return label_map.get(var_key, var_key)

    suggestions = []
    for comp in loadings_df.columns:
        sorted_vars = loadings_df[comp].abs().sort_values(ascending=False)
        top_vars = sorted_vars.head(top_n)
        top_var_name = _translate(list(top_vars.index)[0])
        suggestions.append(
            {
                "component": int(comp),
                "suggested_name": f"因子{comp + 1}（{top_var_name}驱动）",
                "top_variables": [_translate(v) for v in top_vars.index],
                "top_loadings": [float(loadings_df.loc[v, comp]) for v in top_vars.index],
            }
        )
    return suggestions


def _resolve_columns_to_fields(columns: list[str]) -> dict[str, dict[str, str]]:
    """
    将列名（可能是英文 col_key 或中文 field_name）解析为结构化字段映射。

    Returns:
        {col_name: {"source": ..., "metric_name": ..., "caliber": ..., "region_name": ..., "region_scope": ...}}
    """
    key_map = get_col_key_to_field_map()
    resolved: dict[str, dict[str, str]] = {}

    for col in columns:
        # 优先通过英文 col_key 映射查找
        if col in key_map:
            resolved[col] = key_map[col]
            continue

        # 回退：通过中文 field_name + SOURCE_TABLES 解析
        for sheet_name in SOURCE_TABLES:
            if sheet_name == "Sheet1":
                continue
            try:
                parsed = _parse_history_field_name(sheet_name, col)
                region_name = parsed.get("region_name", "")
                resolved[col] = {
                    "source": parsed.get("source", SOURCE_TABLES.get(sheet_name, "")),
                    "metric_name": parsed.get("metric_name", ""),
                    "caliber": parsed.get("caliber", ""),
                    "region_name": region_name,
                    "region_scope": _infer_region_scope(region_name),
                    "product_category": parsed.get("product_category", ""),
                }
                break
            except ValueError:
                continue

    return resolved


def _load_data_from_long_table(
    col_fields: dict[str, dict[str, str]],
    history_window: int = 36,
    fillna: bool = False,
) -> pd.DataFrame:
    """
    从长表 market_import_monthly 按结构化条件查询数据，构建宽表。

    实现细节：先按数据源分别调用 _read_history_table_from_sqlite 拉取宽表，
    然后取交集列、合并、过滤窗口期。这样测试可对 _read_history_table_from_sqlite
    做 patch，整个数据通路可控。

    Args:
        col_fields: {col_name: {source, metric_name, caliber, region_name, region_scope}} 映射
        history_window: 历史窗口月数
        fillna: 是否填充缺失值为 0
    """
    if not col_fields:
        return pd.DataFrame()

    # 收集需要查询的 sheet 名称
    sheet_to_cols: dict[str, list[str]] = {}
    for col_name, fields in col_fields.items():
        sheet_name = None
        for sname, src in SOURCE_TABLES.items():
            if sname == "Sheet1":
                continue
            if src == fields.get("source"):
                sheet_name = sname
                break
        if sheet_name is None:
            continue
        sheet_to_cols.setdefault(sheet_name, []).append(col_name)

    frames: list[pd.DataFrame] = []

    for sheet_name, cols in sheet_to_cols.items():
        try:
            wide = _read_history_table_from_sqlite(sheet_name)
        except Exception as _exc:
            logger.warning("读取 sheet %s 失败: %s", sheet_name, _exc)
            continue

        if wide is None or wide.empty:
            continue

        # 仅保留 date + 请求的列
        keep_cols = [c for c in cols if c in wide.columns]
        if not keep_cols:
            continue
        sub = wide[["date", *keep_cols]].copy()
        frames.append(sub)

    if not frames:
        return pd.DataFrame()

    # 合并所有指标（按 date 对齐）
    df = frames[0]
    for f in frames[1:]:
        df = df.merge(f, on="date", how="outer")

    df = df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)
    df = df.tail(history_window).reset_index(drop=True)

    if fillna:
        for col_name in col_fields:
            if col_name in df.columns:
                df[col_name] = df[col_name].fillna(0)

    return df


def _load_raw_data_for_diagnosis(
    columns: list[str],
    history_window: int = 36,
) -> pd.DataFrame:
    """
    加载原始数据用于诊断（不做 fillna，保留真实缺失值）。
    支持英文 col_key 和中文 field_name 两种格式的列名。
    """
    col_fields = _resolve_columns_to_fields(columns)
    return _load_data_from_long_table(col_fields, history_window, fillna=False)


def diagnose_factor_data(
    columns: list[str],
    history_window: int = 36,
) -> list[dict[str, Any]]:
    """
    诊断指定列的数据质量，判断是否满足因子分析要求。
    最低要求：有效行数 >= 6，缺失率 < 50%
    """
    # 使用不填充 NaN 的原始加载函数，确保缺失率统计准确
    df = _load_raw_data_for_diagnosis(columns, history_window)

    # 构建 col_key → col_label 映射（从 available_columns 获取）
    key_map = get_col_key_to_field_map()
    label_map: dict[str, str] = {}
    for ck, fields in key_map.items():
        metric = fields.get("metric_name", "")
        region = fields.get("region_name", "")
        caliber = fields.get("caliber", "")
        label = INDICATOR_DISPLAY_NAMES.get(metric, metric)
        if caliber and caliber != "当月值":
            label += f"({caliber})"
        if region and region != "合计":
            label += f"({region})"
        label_map[ck] = label

    # 旧格式兼容：中文 field_name → label
    indicators = get_available_indicators()
    for ind in indicators:
        if ind["value"] not in label_map:
            label_map[ind["value"]] = ind["label"]

    result = []
    for col in columns:
        label = label_map.get(col, col)

        if df.empty or col not in df.columns:
            result.append(
                {
                    "variable": col,
                    "label": label,
                    "total_rows": 0,
                    "valid_rows": 0,
                    "missing_rows": 0,
                    "missing_pct": 100.0,
                    "ok": False,
                    "reason": "指标不在数据库中，请检查数据是否已导入",
                }
            )
            continue

        total = len(df)
        series = df[col]  # 已经是 numeric，保留 NaN
        valid = int(series.notna().sum())
        missing = total - valid
        missing_pct = round(missing / total * 100, 1) if total > 0 else 100.0

        ok = valid >= 6 and missing_pct < 50.0
        reason = None
        if not ok:
            if valid < 6:
                reason = f"有效数据仅 {valid} 行（至少需要 6 行）"
            else:
                reason = f"缺失率 {missing_pct}%（超过 50% 阈值）"

        result.append(
            {
                "variable": col,
                "label": label,
                "total_rows": total,
                "valid_rows": valid,
                "missing_rows": missing,
                "missing_pct": missing_pct,
                "ok": ok,
                "reason": reason,
            }
        )

    return result


def calculate_factor_analysis(
    method: Literal["pca", "famd"],
    variables: list[str],
    n_components: int | None = None,
    history_window: int = 36,
) -> dict[str, Any]:
    """因子分析主入口"""
    df = load_analysis_data(variables, history_window)

    if method == "pca":
        return run_pca_analysis(df, variables, n_components)
    elif method == "famd":
        # 分类变量检测（唯一值 < 10 的视为分类）
        num_vars = []
        cat_vars = []
        for var in variables:
            if var not in df.columns:
                continue
            if df[var].dtype in ["object", "category"] or df[var].nunique() < 10:
                cat_vars.append(var)
            else:
                num_vars.append(var)

        if not num_vars:
            raise ValueError("FAMD 需要至少一个数值变量")

        if not cat_vars:
            return run_pca_analysis(df, num_vars, n_components)
        return run_famd_analysis(df, num_vars, cat_vars, n_components)
    else:
        raise ValueError(f"不支持的分析方法: {method}")
