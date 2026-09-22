"""市场数据适配器 — 统一多数据源访问接口

将 demo/tushare/wind/akshare/xtquant 等不同数据源统一为 pandas DataFrame 格式输出。
通过 _SUPPORTED_SOURCES 白名单控制可用数据源，避免未授权数据源注入。
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any

import pandas as pd

from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI, _ensure_xtquant_loaded
from backend.src.apps.market_data.infrastructure.market_insight_service import get_market_insight_history_table
from backend.src.shared.common.db_path import get_db_path

_SUPPORTED_SOURCES = {"demo", "tushare", "wind", "internal", "akshare", "xtquant"}
_PROJECT_SOURCE_LABELS = {
    "market-data:roujiaosuo": "市场分析/数据/肉交所",
    "market-data:beefo": "市场分析/数据/必孚",
    "market-data:mooket": "市场分析/数据/牧集",
    "market-data:import-data": "市场分析/数据/牛肉进口",
    "quant:akshare": "量化交易/akshare",
    "quant:xtquant": "量化交易/xtquant",
    "quant:csv": "量化交易/CSV",
}
_QUANT_SOURCE_ALIAS = {
    "quant:akshare": "akshare",
    "quant:xtquant": "xtquant",
}
_QUANT_DEFAULT_SYMBOLS = {
    "quant:akshare": "000001.SZ",
    "quant:xtquant": "000001.SZ",
}
_PROJECT_FIELD_LABELS = {
    "total_import": "总进口量",
    "brazil": "巴西进口量",
    "argentina": "阿根廷进口量",
    "uruguay": "乌拉圭进口量",
    "usa": "美国进口量",
    "australia": "澳大利亚进口量",
    "new_zealand": "新西兰进口量",
    "arrive_actual": "到港数量",
    "open": "开盘价",
    "high": "最高价",
    "low": "最低价",
    "close": "收盘价",
    "price": "价格",
    "spot_price": "现货价",
    "metric_value": "指标值",
    "change_value": "变动值",
    "change_ratio": "变动比例",
    "avg_price": "均价",
    "index_value": "指数",
    "volume": "成交量",
    "import_volume": "进口量",
    "value": "数值",
}

_IMPORT_DATA_FIELD_ALIASES = {
    "total_import": ["总计", "合计"],
    "brazil": ["巴西"],
    "argentina": ["阿根廷"],
    "uruguay": ["乌拉圭"],
    "usa": ["美国"],
    "australia": ["澳大利亚"],
    "new_zealand": ["新西兰"],
    "arrive_actual": ["到港数量", "实际到港数量"],
}


ROUJIAOSUO_DB_PATH = get_db_path("roujiaosuo_products.db")
MARKET_PRICES_DB_PATH = get_db_path("market_prices.db")


def _map_frequency_to_period(frequency: str) -> str:
    normalized = str(frequency or "D").upper()
    mapping = {
        "D": "1d",
        "W": "1w",
        "M": "1mon",
        "Q": "1q",
        "Y": "1y",
    }
    return mapping.get(normalized, "1d")


def _normalize_project_points(points: list[dict[str, Any]], field: str) -> list[dict[str, Any]]:
    grouped: dict[str, list[float]] = defaultdict(list)
    for item in points:
        timestamp = str(item.get("month") or item.get("timestamp") or item.get("date") or "").strip()
        value = item.get(field)
        if not timestamp or value is None:
            continue
        try:
            numeric_value = float(value)
        except (TypeError, ValueError):
            continue
        grouped[timestamp].append(numeric_value)

    normalized = []
    for timestamp in sorted(grouped.keys()):
        values = grouped[timestamp]
        if not values:
            continue
        normalized.append({"timestamp": timestamp, "value": round(sum(values) / len(values), 6)})
    return normalized


def _collapse_points_by_frequency(points: list[dict[str, Any]], frequency: str) -> list[dict[str, Any]]:
    if not points:
        return []
    frame = pd.DataFrame(points)
    if frame.empty or "timestamp" not in frame.columns or "value" not in frame.columns:
        return []
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    frame = frame.dropna(subset=["timestamp", "value"]).sort_values("timestamp")
    if frame.empty:
        return []

    freq = str(frequency or "D").upper()
    if freq == "M":
        frame["bucket"] = frame["timestamp"].dt.to_period("M")
    elif freq == "Q":
        frame["bucket"] = frame["timestamp"].dt.to_period("Q")
    elif freq == "Y":
        frame["bucket"] = frame["timestamp"].dt.to_period("Y")
    else:
        frame["bucket"] = frame["timestamp"].dt.to_period("D")

    collapsed = frame.groupby("bucket", as_index=False).agg(timestamp=("timestamp", "max"), value=("value", "last"))
    return [
        {"timestamp": row.timestamp.strftime("%Y-%m-%d"), "value": float(row.value)}
        for row in collapsed.itertuples(index=False)
    ]


def _build_exogenous_rows(
    points: list[dict[str, Any]], target_field: str, exogenous_fields: list[str]
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in points or []:
        timestamp = str(item.get("timestamp") or item.get("month") or item.get("date") or "").strip()
        if not timestamp:
            continue
        row: dict[str, Any] = {"timestamp": timestamp}
        has_value = False
        for field in exogenous_fields:
            if field == target_field:
                continue
            value = item.get(field)
            if value is None:
                continue
            try:
                row[field] = float(value)
                has_value = True
            except (TypeError, ValueError):
                continue
        if has_value:
            rows.append(row)
    return rows


def _sanitize_exogenous_fields(source_key: str, target_field: str, exogenous_fields: list[str] | None) -> list[str]:
    allowed_fields = {
        "market-data:roujiaosuo": {"avg_price", "index_value", "volume"},
        "market-data:beefo": set(),
        "market-data:mooket": {"metric_value", "change_value", "change_ratio"},
        "market-data:import-data": {
            "brazil",
            "argentina",
            "uruguay",
            "usa",
            "australia",
            "new_zealand",
            "arrive_actual",
        },
        "quant:akshare": {"open", "high", "low", "volume"},
        "quant:xtquant": {"open", "high", "low", "volume"},
        "quant:csv": set(),
    }
    resolved = []
    for field in exogenous_fields or []:
        normalized = str(field or "").strip()
        if not normalized or normalized == target_field:
            continue
        if normalized in allowed_fields.get(source_key, set()) and normalized not in resolved:
            resolved.append(normalized)
    return resolved


def _validate_time_series_preview(points: list[dict[str, Any]], frequency: str, min_rows: int = 6) -> dict[str, Any]:
    """预览/验证时间序列数据（保留旧实现，新代码使用 _build_preview_payload）"""
    frame = pd.DataFrame(points or [])
    normalized_frequency = str(frequency or "D").upper()
    if frame.empty:
        return {
            "valid": False,
            "message": "未检测到可用时间序列数据",
            "frequency": normalized_frequency,
            "row_count": 0,
            "min_rows": min_rows,
            "start": None,
            "end": None,
            "duplicate_count": 0,
            "invalid_time_count": 0,
            "invalid_value_count": 0,
            "irregular_gap_count": 0,
            "regularity_ratio": None,
            "warnings": ["请先确认时间范围与字段映射"],
            "blocking_warnings": ["未检测到可用时间序列数据"],
            "checklist": [
                {"key": "non_empty", "label": "存在可用样本", "passed": False, "detail": "未检测到可用时间序列数据"},
                {"key": "numeric", "label": "数值字段可解析", "passed": False, "detail": "未检测到可用时间序列数据"},
                {"key": "timestamp", "label": "时间字段可解析", "passed": False, "detail": "未检测到可用时间序列数据"},
                {
                    "key": "min_rows",
                    "label": f"样本数 ≥ {min_rows}",
                    "passed": False,
                    "detail": f"有效样本数不足 {min_rows} 条",
                },
                {"key": "regular", "label": "时间间隔规整", "passed": False, "detail": "无法判断时间间隔"},
            ],
            "points": [],
        }

    timestamps = pd.to_datetime(frame["timestamp"], errors="coerce")
    values = pd.to_numeric(frame["value"], errors="coerce")
    if normalized_frequency == "M":
        timestamps = timestamps.dt.to_period("M").dt.to_timestamp()
    elif normalized_frequency == "Q":
        timestamps = timestamps.dt.to_period("Q").dt.to_timestamp()
    elif normalized_frequency == "Y":
        timestamps = timestamps.dt.to_period("Y").dt.to_timestamp()
    invalid_time_count = int(timestamps.isna().sum())
    invalid_value_count = int(values.isna().sum())
    valid_frame = pd.DataFrame({"timestamp": timestamps, "value": values}).dropna(subset=["timestamp", "value"])
    duplicate_count = int(valid_frame["timestamp"].duplicated().sum())
    warnings: list[str] = []
    blocking_warnings: list[str] = []
    if invalid_time_count:
        warnings.append(f"发现 {invalid_time_count} 条无法解析的时间记录")
        blocking_warnings.append("存在无法解析的时间记录")
    if invalid_value_count:
        warnings.append(f"发现 {invalid_value_count} 条无法转为数值的记录")
        blocking_warnings.append("存在无法转为数值的记录")
    if duplicate_count:
        warnings.append(f"发现 {duplicate_count} 个重复时间点，导入时将自动聚合")
    if len(valid_frame) < min_rows:
        warnings.append(f"有效样本数不足，至少需要 {min_rows} 条")
        blocking_warnings.append(f"有效样本数不足 {min_rows} 条")

    irregular_gap_count = 0
    regularity_ratio = None
    regular_passed = True
    regular_detail = "时间间隔规整"
    if not valid_frame.empty:
        deduped = valid_frame.sort_values("timestamp")
        if deduped["timestamp"].duplicated().any():
            deduped = deduped.groupby("timestamp", as_index=False)["value"].mean()
        if normalized_frequency in {"M", "Q", "Y"}:
            expected_period = {
                "M": "MS",
                "Q": "QS",
                "Y": "YS",
            }[normalized_frequency]
            expected_index = pd.date_range(
                start=deduped["timestamp"].min(),
                end=deduped["timestamp"].max(),
                freq=expected_period,
            )
            irregular_gap_count = max(0, len(expected_index) - len(deduped))
            regularity_ratio = round(float(len(deduped) / len(expected_index)), 4) if len(expected_index) else 1.0
            regular_passed = irregular_gap_count == 0
            regular_detail = (
                "时间间隔规整"
                if regular_passed
                else f"发现 {irregular_gap_count} 个缺失周期，规整度 {round((regularity_ratio or 0) * 100)}%"
            )
            if irregular_gap_count > 0:
                warnings.append(f"发现 {irregular_gap_count} 个缺失周期，序列存在断档")
                blocking_warnings.append("时间间隔不规则，建议先补齐缺失周期后再导入")
        else:
            diffs = deduped["timestamp"].diff().dropna()
            if not diffs.empty:
                freq_mode = diffs.mode()
                typical_gap = freq_mode.iloc[0] if not freq_mode.empty else diffs.iloc[0]
                irregular_gap_count = int((diffs != typical_gap).sum())
                regularity_ratio = round(float((diffs == typical_gap).mean()), 4)
                regular_passed = irregular_gap_count == 0
                regular_detail = (
                    "时间间隔规整"
                    if regular_passed
                    else f"发现 {irregular_gap_count} 个不规则时间间隔，规整度 {round((regularity_ratio or 0) * 100)}%"
                )
                if irregular_gap_count > 0:
                    warnings.append(f"发现 {irregular_gap_count} 个不规则时间间隔，可能不是严格等频序列")
                    blocking_warnings.append("时间间隔不规则，建议先补齐或重采样后再导入")

    valid = len(blocking_warnings) == 0
    start = valid_frame["timestamp"].min().strftime("%Y-%m-%d") if not valid_frame.empty else None
    end = valid_frame["timestamp"].max().strftime("%Y-%m-%d") if not valid_frame.empty else None
    preview_points = [
        {
            "timestamp": row.timestamp.strftime("%Y-%m-%d"),
            "value": float(row.value),
        }
        for row in valid_frame.sort_values("timestamp").head(12).itertuples(index=False)
    ]
    checklist = [
        {
            "key": "non_empty",
            "label": "存在可用样本",
            "passed": len(valid_frame) > 0,
            "detail": f"有效样本 {len(valid_frame)} 条",
        },
        {
            "key": "numeric",
            "label": "数值字段可解析",
            "passed": invalid_value_count == 0,
            "detail": "全部 value 可解析" if invalid_value_count == 0 else f"存在 {invalid_value_count} 条坏数值",
        },
        {
            "key": "timestamp",
            "label": "时间字段可解析",
            "passed": invalid_time_count == 0,
            "detail": "全部 timestamp 可解析" if invalid_time_count == 0 else f"存在 {invalid_time_count} 条坏时间",
        },
        {
            "key": "min_rows",
            "label": f"样本数 ≥ {min_rows}",
            "passed": len(valid_frame) >= min_rows,
            "detail": f"当前样本 {len(valid_frame)} 条",
        },
        {"key": "regular", "label": "时间间隔规整", "passed": regular_passed, "detail": regular_detail},
    ]
    return {
        "valid": valid,
        "message": "可用于 sktime" if valid else "当前序列不满足严格的 sktime 导入要求",
        "frequency": str(frequency or "D").upper(),
        "row_count": int(len(valid_frame)),
        "min_rows": min_rows,
        "start": start,
        "end": end,
        "duplicate_count": duplicate_count,
        "invalid_time_count": invalid_time_count,
        "invalid_value_count": invalid_value_count,
        "irregular_gap_count": irregular_gap_count,
        "regularity_ratio": regularity_ratio,
        "warnings": warnings,
        "blocking_warnings": blocking_warnings,
        "checklist": checklist,
        "points": preview_points,
    }


def _build_quant_source_snapshot(
    symbol: str,
    provider: str,
    connected: bool,
    message: str,
    warnings: list[str] | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    normalized_symbol = str(symbol or "").strip().upper()
    normalized_provider = str(provider or "").strip().lower()
    final_warnings = list(warnings or [])
    if not normalized_symbol:
        final_warnings.append("未提供量化行情标的，当前仅能返回默认示例范围")
    resolved_status = status or ("ready" if connected else "disconnected")
    return {
        "symbol": normalized_symbol or "UNKNOWN",
        "connected": connected,
        "status": resolved_status,
        "provider_message": message,
        "provider": normalized_provider,
        "warnings": final_warnings,
    }


def _probe_xtquant_status(symbol: str) -> dict[str, Any]:
    normalized_symbol = str(symbol or "").strip() or "000001.SZ"
    if not _ensure_xtquant_loaded():
        return _build_quant_source_snapshot(
            symbol=normalized_symbol,
            provider="xtquant",
            connected=False,
            status="unavailable",
            message="xtquant 模块未安装或未加载，当前环境无法连接 QMT 数据终端",
            warnings=["请先安装 xtquant，并确认运行环境可访问 QMT 客户端"],
        )

    try:
        api = DataAPI(prefer_source="xtquant")
        rows = api.get_kline(
            symbol=normalized_symbol,
            period="1d",
            count=5,
            end_date=datetime.now().strftime("%Y-%m-%d"),
        )
        if rows:
            return _build_quant_source_snapshot(
                symbol=normalized_symbol,
                provider="xtquant",
                connected=True,
                status="ready",
                message=f"xtquant 真实终端已连接，可直接读取 {normalized_symbol} 历史行情",
                warnings=[],
            )
        return _build_quant_source_snapshot(
            symbol=normalized_symbol,
            provider="xtquant",
            connected=False,
            status="degraded",
            message="xtquant 已加载，但未读取到可用历史行情",
            warnings=["请确认 QMT 已登录、行情权限正常且标的代码有效"],
        )
    except Exception as exc:
        return _build_quant_source_snapshot(
            symbol=normalized_symbol,
            provider="xtquant",
            connected=False,
            status="error",
            message=f"xtquant 终端探测失败：{exc}",
            warnings=["请先启动 QMT/xtquant 客户端，再重试预检查"],
        )


def _normalize_kline_points(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    points: list[dict[str, Any]] = []
    for row in rows or []:
        raw_date = str(row.get("date") or row.get("timestamp") or "").strip()
        if not raw_date:
            continue
        timestamp = raw_date[:10]
        normalized_point = {"timestamp": timestamp}
        for field in ("open", "high", "low", "close", "volume"):
            value = row.get(field)
            if value is None:
                normalized_point[field] = None
                continue
            try:
                normalized_point[field] = float(value)
            except (TypeError, ValueError):
                normalized_point[field] = None
        normalized_point["value"] = normalized_point.get("close")
        points.append(normalized_point)
    return points


def _load_quant_series(
    source_key: str,
    field: str,
    symbol: str | None,
    start_date: str | None,
    end_date: str | None,
    frequency: str,
) -> dict[str, Any]:
    provider = _QUANT_SOURCE_ALIAS[source_key]
    symbol = str(symbol or _QUANT_DEFAULT_SYMBOLS.get(source_key, "000001.SZ")).strip() or "000001.SZ"
    normalized_start = start_date or "2024-01-01"
    normalized_end = end_date or datetime.now().strftime("%Y-%m-%d")

    if provider == "xtquant":
        status = _probe_xtquant_status(symbol)
        if not status["connected"]:
            return {
                "points": [],
                "source_status": status,
            }
        try:
            api = DataAPI(prefer_source=provider)
            rows = api.get_kline(
                symbol=symbol,
                period=_map_frequency_to_period(frequency),
                count=800,
                start_date=normalized_start,
                end_date=normalized_end,
            )
            points = _normalize_kline_points(rows)
            return {
                "points": points,
                "source_status": _build_quant_source_snapshot(
                    symbol=symbol,
                    provider=provider,
                    connected=bool(points),
                    status="ready" if points else "degraded",
                    message=f"xtquant 真实历史行情已接入，当前标的为 {symbol}",
                    warnings=[] if points else ["xtquant 已连接，但未拉取到可用 K 线数据，请检查时间范围"],
                ),
            }
        except Exception as exc:
            return {
                "points": [],
                "source_status": _build_quant_source_snapshot(
                    symbol=symbol,
                    provider=provider,
                    connected=False,
                    status="error",
                    message=f"xtquant 历史行情拉取失败：{exc}",
                    warnings=["请检查 QMT 客户端、账户登录状态与标的权限"],
                ),
            }

    try:
        api = DataAPI(prefer_source=provider)
        rows = api.get_kline(
            symbol=symbol,
            period=_map_frequency_to_period(frequency),
            count=800,
            start_date=normalized_start,
            end_date=normalized_end,
        )
        points = _normalize_kline_points(rows)
        return {
            "points": points,
            "source_status": _build_quant_source_snapshot(
                symbol=symbol,
                provider=provider,
                connected=bool(points),
                message=f"{provider} 真实历史行情已接入，当前默认标的为 {symbol}",
                warnings=[] if points else ["未拉取到可用 K 线数据，请检查时间范围或网络环境"],
            ),
        }
    except Exception as exc:
        return {
            "points": [],
            "source_status": _build_quant_source_snapshot(
                symbol=symbol,
                provider=provider,
                connected=False,
                message=f"{provider} 历史行情拉取失败：{exc}",
                warnings=["请检查外网、代理或数据源依赖配置"],
            ),
        }


def _validate_sktime_points(points: list[dict[str, Any]], frequency: str, min_rows: int = 6) -> list[dict[str, Any]]:
    if len(points) < min_rows:
        raise ValueError(f"当前数据仅 {len(points)} 条，至少需要 {min_rows} 条有效时间序列数据")

    frame = pd.DataFrame(points)
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    frame = frame.dropna(subset=["timestamp", "value"]).sort_values("timestamp")
    if frame.empty or len(frame) < min_rows:
        raise ValueError("清洗后的时间序列有效样本不足，无法用于 sktime")
    if frame["timestamp"].duplicated().any():
        frame = frame.groupby("timestamp", as_index=False)["value"].mean()
    if frame["value"].isna().any():
        raise ValueError("序列包含无法转换的数值字段，不能用于 sktime")

    timestamp_format = "%Y-%m-%d"
    if str(frequency or "D").upper() == "M":
        frame["timestamp"] = frame["timestamp"].dt.to_period("M").dt.to_timestamp()
    return [
        {"timestamp": item.timestamp.strftime(timestamp_format), "value": float(item.value)}
        for item in frame.itertuples(index=False)
    ]


def _build_preview_payload(raw_points: list[dict[str, Any]], frequency: str, min_rows: int = 6) -> dict[str, Any]:
    """构建预览数据，与 _validate_sktime_points 保持一致的验证逻辑"""
    if not raw_points or len(raw_points) < min_rows:
        raise ValueError(
            f"当前数据仅 {len(raw_points) if raw_points else 0} 条，至少需要 {min_rows} 条有效时间序列数据"
        )

    frame = pd.DataFrame(raw_points)
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    frame = frame.dropna(subset=["timestamp", "value"]).sort_values("timestamp")
    if frame.empty or len(frame) < min_rows:
        raise ValueError("清洗后的时间序列有效样本不足，无法用于 sktime")
    if frame["timestamp"].duplicated().any():
        frame = frame.groupby("timestamp", as_index=False)["value"].mean()
    if frame["value"].isna().any():
        raise ValueError("序列包含无法转换的数值字段，不能用于 sktime")

    timestamp_format = "%Y-%m-%d"
    if str(frequency or "D").upper() == "M":
        frame["timestamp"] = frame["timestamp"].dt.to_period("M").dt.to_timestamp()

    points = [
        {"timestamp": item.timestamp.strftime(timestamp_format), "value": float(item.value)}
        for item in frame.itertuples(index=False)
    ]
    return {
        "points": points,
        "total_rows": len(points),
        "start_date": points[0]["timestamp"] if points else None,
        "end_date": points[-1]["timestamp"] if points else None,
    }


def _load_roujiaosuo_series(field: str, start_date: str | None, end_date: str | None) -> list[dict[str, Any]]:
    query = "SELECT 更新时间 as timestamp, 价格_元_吨, 数量_吨 FROM products WHERE 更新时间 IS NOT NULL"
    frame = pd.read_sql_query(query, f"sqlite:///{ROUJIAOSUO_DB_PATH}")
    field_mapping = {
        "price": "价格_元_吨",
        "volume": "数量_吨",
    }
    target_column = field_mapping.get(field)
    if not target_column or target_column not in frame.columns:
        raise ValueError("肉交所当前仅支持价格或数量字段映射为 sktime 主序列")
    rows = frame.rename(columns={target_column: "value"})[["timestamp", "value"]].to_dict(orient="records")
    points = _normalize_project_points(rows, "value")
    if start_date:
        points = [item for item in points if item["timestamp"] >= start_date]
    if end_date:
        points = [item for item in points if item["timestamp"] <= end_date]
    return points


def _load_beefo_series(field: str, start_date: str | None, end_date: str | None) -> list[dict[str, Any]]:
    if field != "price":
        raise ValueError("必孚当前仅支持价格字段映射为 sktime 主序列")
    query = "SELECT p.date as timestamp, p.price as value FROM prices p JOIN products pr ON p.sku_code = pr.sku_code WHERE pr.data_source = '必孚数据' AND p.date IS NOT NULL AND p.price IS NOT NULL"
    frame = pd.read_sql_query(query, f"sqlite:///{MARKET_PRICES_DB_PATH}")
    points = _normalize_project_points(frame.to_dict(orient="records"), "value")
    if start_date:
        points = [item for item in points if item["timestamp"] >= start_date]
    if end_date:
        points = [item for item in points if item["timestamp"] <= end_date]
    return points


def _load_mooket_series(field: str, start_date: str | None, end_date: str | None) -> list[dict[str, Any]]:
    """Mooket 数据加载：从 market_prices.db 的 prices 表读取价格时序数据。"""
    if field != "price":
        raise ValueError("Mooket 当前仅支持价格字段映射为 sktime 主序列")
    query = "SELECT p.date as timestamp, p.price as value FROM prices p JOIN products pr ON p.sku_code = pr.sku_code WHERE pr.data_source = '牧集数据' AND p.date IS NOT NULL AND p.price IS NOT NULL"
    frame = pd.read_sql_query(query, f"sqlite:///{MARKET_PRICES_DB_PATH}")
    points = _normalize_project_points(frame.to_dict(orient="records"), "value")
    if start_date:
        points = [item for item in points if item["timestamp"] >= start_date]
    if end_date:
        points = [item for item in points if item["timestamp"] <= end_date]
    return points


def _load_import_data_series(field: str, start_date: str | None, end_date: str | None) -> list[dict[str, Any]]:
    response = get_market_insight_history_table(
        sheet_name="商务部",
        filters={},
        page=1,
        page_size=500,
        keyword="",
    )
    raw_rows = response.get("pivot_rows", []) or []
    aliases = _IMPORT_DATA_FIELD_ALIASES.get(field, [])
    if not aliases:
        raise ValueError(f"牛肉进口当前不支持字段：{field}")

    resolved_field: str | None = None
    for alias in aliases:
        if raw_rows and any(alias in row for row in raw_rows if isinstance(row, dict)):
            resolved_field = alias
            break
    if not resolved_field:
        available_fields = []
        if raw_rows and isinstance(raw_rows[0], dict):
            available_fields = [key for key in raw_rows[0] if key not in {"sheet_name", "month"}]
        raise ValueError(
            f"未在商务部透视表中找到字段映射：{field}，当前可用列：{', '.join(available_fields[:12]) or '无'}"
        )

    points = _normalize_project_points(raw_rows, resolved_field)
    points = _collapse_points_by_frequency(points, "M")
    if start_date:
        points = [item for item in points if item["timestamp"] >= f"{start_date[:7]}-01"]
    if end_date:
        end_month = pd.Period(end_date[:7], freq="M").end_time.strftime("%Y-%m-%d")
        points = [item for item in points if item["timestamp"] <= end_month]
    return points


def preview_project_series(
    source_key: str,
    field: str,
    exogenous_fields: list[str] | None = None,
    symbol: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    frequency: str = "M",
) -> dict[str, Any]:
    normalized_source = str(source_key or "").strip()
    normalized_field = str(field or "").strip()
    normalized_frequency = str(frequency or "D").upper()
    if normalized_source == "market-data:import-data":
        normalized_frequency = "M"
    if normalized_source == "market-data:roujiaosuo":
        raw_points = _load_roujiaosuo_series(normalized_field, start_date, end_date)
    elif normalized_source == "market-data:beefo":
        raw_points = _load_beefo_series(normalized_field, start_date, end_date)
    elif normalized_source == "market-data:mooket":
        raw_points = _load_mooket_series(normalized_field, start_date, end_date)
    elif normalized_source == "market-data:import-data":
        raw_points = _load_import_data_series(normalized_field, start_date, end_date)
    elif normalized_source in {"quant:akshare", "quant:xtquant"}:
        quant_result = _load_quant_series(
            normalized_source,
            normalized_field,
            symbol,
            start_date,
            end_date,
            normalized_frequency,
        )
        raw_points = quant_result["points"]
    else:
        raise ValueError("不支持的项目数据源预检查")

    sanitized_exogenous_fields = _sanitize_exogenous_fields(normalized_source, normalized_field, exogenous_fields)
    min_rows = 6 if normalized_source != "quant:csv" else 3
    preview = _build_preview_payload(raw_points, normalized_frequency, min_rows=min_rows)
    exogenous_points = _build_exogenous_rows(raw_points, normalized_field, sanitized_exogenous_fields)
    payload = {
        "source_key": normalized_source,
        "source_label": _PROJECT_SOURCE_LABELS.get(normalized_source, normalized_source),
        "field": normalized_field,
        "field_label": _PROJECT_FIELD_LABELS.get(normalized_field, normalized_field),
        "frequency": normalized_frequency,
        "exogenous_fields": sanitized_exogenous_fields,
        "exogenous_field_labels": [_PROJECT_FIELD_LABELS.get(item, item) for item in sanitized_exogenous_fields],
        "exogenous_points": exogenous_points[:12],
        "preview": preview,
        "points": preview["points"],
    }
    if normalized_source in _QUANT_SOURCE_ALIAS:
        payload["source_status"] = quant_result["source_status"]
    return payload


def test_project_source(source_key: str, symbol: str | None = None) -> dict[str, Any]:
    normalized_source = str(source_key or "").strip()
    normalized_symbol = str(symbol or "").strip() or _QUANT_DEFAULT_SYMBOLS.get(normalized_source, "000001.SZ")
    if normalized_source == "quant:xtquant":
        return _probe_xtquant_status(normalized_symbol)
    if normalized_source == "quant:akshare":
        try:
            api = DataAPI(prefer_source="akshare")
            rows = api.get_kline(
                symbol=normalized_symbol, period="1d", count=5, end_date=datetime.now().strftime("%Y-%m-%d")
            )
            if rows:
                return _build_quant_source_snapshot(
                    symbol=normalized_symbol,
                    provider="akshare",
                    connected=True,
                    status="ready",
                    message=f"akshare 连接正常，可读取 {normalized_symbol} 历史行情",
                    warnings=[],
                )
            return _build_quant_source_snapshot(
                symbol=normalized_symbol,
                provider="akshare",
                connected=False,
                status="degraded",
                message="akshare 可访问，但未返回可用历史数据",
                warnings=["请检查标的代码、网络环境与时间范围"],
            )
        except Exception as exc:
            return _build_quant_source_snapshot(
                symbol=normalized_symbol,
                provider="akshare",
                connected=False,
                status="error",
                message=f"akshare 连接测试失败：{exc}",
                warnings=["请检查外网、代理或 akshare 依赖配置"],
            )
    raise ValueError("当前来源不支持单独测试连接")


def get_project_series(
    source_key: str,
    field: str,
    exogenous_fields: list[str] | None = None,
    symbol: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    frequency: str = "M",
) -> dict[str, Any]:
    normalized_source = str(source_key or "").strip()
    normalized_field = str(field or "").strip()
    normalized_frequency = str(frequency or "D").upper()
    sanitized_exogenous_fields = _sanitize_exogenous_fields(normalized_source, normalized_field, exogenous_fields)
    if normalized_source not in _PROJECT_SOURCE_LABELS:
        raise ValueError(f"不支持的项目数据源: {source_key}")
    if not normalized_field:
        raise ValueError("项目数据字段不能为空")

    points: list[dict[str, Any]]
    raw_points: list[dict[str, Any]]
    min_rows = 6
    source_status: dict[str, Any] | None = None

    if normalized_source == "market-data:import-data":
        raw_points = _load_import_data_series(normalized_field, start_date, end_date)
        points = raw_points
        normalized_frequency = "M"
    elif normalized_source == "market-data:roujiaosuo":
        raw_points = _load_roujiaosuo_series(normalized_field, start_date, end_date)
        points = raw_points
        normalized_frequency = "D"
    elif normalized_source == "market-data:beefo":
        raw_points = _load_beefo_series(normalized_field, start_date, end_date)
        points = raw_points
        normalized_frequency = "D"
    elif normalized_source == "market-data:mooket":
        raw_points = _load_mooket_series(normalized_field, start_date, end_date)
        points = raw_points
        normalized_frequency = "D"
    elif normalized_source in {"quant:akshare", "quant:xtquant"}:
        quant_result = _load_quant_series(
            normalized_source,
            normalized_field,
            symbol,
            start_date,
            end_date,
            normalized_frequency,
        )
        source_status = quant_result["source_status"]
        raw_points = quant_result["points"]
        points = []
        for item in raw_points:
            value = item.get(normalized_field)
            if value is None:
                continue
            points.append({"timestamp": item["timestamp"], "value": float(value)})
    else:
        raise ValueError("当前内部数据源尚未完成结构转换，请先使用已适配来源")

    points = _validate_sktime_points(points, normalized_frequency, min_rows=min_rows)
    if not points:
        raise ValueError("所选内部数据在时间范围内无可用记录")
    exogenous_points = _build_exogenous_rows(raw_points, normalized_field, sanitized_exogenous_fields)
    payload = {
        "source_key": normalized_source,
        "source_label": _PROJECT_SOURCE_LABELS[normalized_source],
        "field": normalized_field,
        "field_label": _PROJECT_FIELD_LABELS.get(normalized_field, normalized_field),
        "frequency": normalized_frequency,
        "exogenous_fields": sanitized_exogenous_fields,
        "exogenous_field_labels": [_PROJECT_FIELD_LABELS.get(item, item) for item in sanitized_exogenous_fields],
        "exogenous_points": exogenous_points,
        "points": points,
    }
    if source_status is not None:
        payload["source_status"] = source_status
    return payload


def get_market_series(source: str, symbol: str, start_date: str, end_date: str, frequency: str) -> dict[str, Any]:
    normalized_source = source.lower().strip()
    normalized_frequency = str(frequency or "D").upper()
    if normalized_source not in _SUPPORTED_SOURCES:
        raise ValueError(f"不支持的行情源: {source}")

    if normalized_source in {"akshare", "xtquant"}:
        quant_result = _load_quant_series(
            f"quant:{normalized_source}",
            "close",
            symbol,
            start_date,
            end_date,
            normalized_frequency,
        )
        points = quant_result["points"]
        if not points:
            raise ValueError(quant_result["source_status"]["provider_message"])
        return {
            "source": normalized_source,
            "symbol": quant_result["source_status"]["symbol"],
            "frequency": normalized_frequency,
            "source_status": quant_result["source_status"],
            "points": points,
        }

    date_range = pd.date_range(start=start_date, end=end_date, freq="D" if normalized_frequency == "D" else "MS")
    if date_range.empty:
        raise ValueError("时间范围内无可用数据")

    base_value = max(len(symbol) * 10, 50)
    points = []
    for index, dt in enumerate(date_range, start=1):
        open_price = float(base_value + index * 1.3)
        close_price = float(open_price + ((index % 5) - 2) * 0.8)
        high_price = float(max(open_price, close_price) + 1.2)
        low_price = float(min(open_price, close_price) - 1.1)
        points.append(
            {
                "timestamp": dt.strftime("%Y-%m-%d"),
                "open": round(open_price, 4),
                "high": round(high_price, 4),
                "low": round(low_price, 4),
                "close": round(close_price, 4),
                "volume": float(1000 + index * 25),
                "value": round(close_price, 4),
            }
        )

    return {
        "source": normalized_source,
        "symbol": symbol,
        "frequency": normalized_frequency,
        "source_status": _build_quant_source_snapshot(
            symbol, normalized_source, True, f"{normalized_source} 示例行情已生成"
        )
        if normalized_source in {"akshare", "xtquant"}
        else None,
        "points": points,
    }
