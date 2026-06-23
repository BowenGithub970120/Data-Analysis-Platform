"""
配置管理：运行时参数读写、forecast 版本 CRUD
"""

from __future__ import annotations

import json
import logging
from typing import Any

from .constants import (
    CONFIG_FILE,
    DEFAULT_EXCEL_PATH,
    DEFAULT_RUNTIME_CONFIG,
    FORECAST_VERSION_FILE,
    _json_safe,
)

logger = logging.getLogger(__name__)


def ensure_config_file() -> None:
    if CONFIG_FILE.exists():
        return
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(
        json.dumps(
            {"excel_path": DEFAULT_EXCEL_PATH, "runtime_config": DEFAULT_RUNTIME_CONFIG},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def _merge_runtime_config(raw: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = dict(DEFAULT_RUNTIME_CONFIG)
    if isinstance(raw, dict):
        for key, value in raw.items():
            if key == "interval_confidence_map" and isinstance(value, dict):
                payload[key] = {**payload[key], **value}
            else:
                payload[key] = value
    return payload


def _sanitize_runtime_config(runtime_config: dict[str, Any]) -> dict[str, Any]:
    merged = _merge_runtime_config(runtime_config)

    # ── model_params 反序列化：旧版或前端可能把 dict 二次 JSON.stringify 成字符串 ──
    # 若不解析，ARIMA/SARIMA/ARIMAX/SARIMAX 的 backtest 会按字符串取 max_p 报 AttributeError
    raw_model_params = merged.get("model_params")
    if isinstance(raw_model_params, str):
        stripped = raw_model_params.strip()
        if stripped and stripped[0] in "{[":
            try:
                parsed = json.loads(stripped)
            except (TypeError, ValueError):
                parsed = None
            if isinstance(parsed, dict):
                merged["model_params"] = parsed
            else:
                merged["model_params"] = None
        else:
            merged["model_params"] = None
    elif raw_model_params is not None and not isinstance(raw_model_params, dict):
        merged["model_params"] = None

    def _to_bool(value: Any, default: bool) -> bool:
        if isinstance(value, bool):
            return value
        if value is None:
            return default
        return bool(value)

    def _normalize_int_list(value: Any, default: list[int], *, min_value: int = 1) -> list[int]:
        if not isinstance(value, list):
            return list(default)
        normalized: list[int] = []
        for item in value:
            try:
                numeric = int(item)
            except (TypeError, ValueError):
                continue
            if numeric >= min_value:
                normalized.append(numeric)
        deduped = sorted(set(normalized))
        return deduped or list(default)

    merged["feature_lag_options"] = _normalize_int_list(
        merged.get("feature_lag_options"), DEFAULT_RUNTIME_CONFIG["feature_lag_options"]
    )
    selected_feature_lags = _normalize_int_list(
        merged.get("selected_feature_lags"), DEFAULT_RUNTIME_CONFIG["selected_feature_lags"]
    )
    merged["selected_feature_lags"] = [
        item for item in selected_feature_lags if item in merged["feature_lag_options"]
    ] or list(DEFAULT_RUNTIME_CONFIG["selected_feature_lags"])
    merged["feature_rolling_windows"] = _normalize_int_list(
        merged.get("feature_rolling_windows"),
        DEFAULT_RUNTIME_CONFIG["feature_rolling_windows"],
        min_value=2,
    )
    merged["feature_calendar_enabled"] = _to_bool(
        merged.get("feature_calendar_enabled"), DEFAULT_RUNTIME_CONFIG["feature_calendar_enabled"]
    )
    merged["feature_include_arrive"] = _to_bool(
        merged.get("feature_include_arrive"), DEFAULT_RUNTIME_CONFIG["feature_include_arrive"]
    )
    merged["feature_include_shipment"] = _to_bool(
        merged.get("feature_include_shipment"), DEFAULT_RUNTIME_CONFIG["feature_include_shipment"]
    )
    merged["feature_include_price"] = _to_bool(
        merged.get("feature_include_price"), DEFAULT_RUNTIME_CONFIG["feature_include_price"]
    )
    merged["residual_correction_enabled"] = _to_bool(
        merged.get("residual_correction_enabled"), DEFAULT_RUNTIME_CONFIG["residual_correction_enabled"]
    )
    try:
        merged["ensemble_max_models"] = max(
            2, min(8, int(merged.get("ensemble_max_models") or DEFAULT_RUNTIME_CONFIG["ensemble_max_models"]))
        )
    except (TypeError, ValueError):
        merged["ensemble_max_models"] = DEFAULT_RUNTIME_CONFIG["ensemble_max_models"]
    return merged


def get_market_insight_config() -> dict[str, Any]:
    ensure_config_file()
    config = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    excel_path = str(config.get("excel_path") or DEFAULT_EXCEL_PATH).strip()
    runtime_config = _sanitize_runtime_config(config.get("runtime_config"))
    return {"excel_path": excel_path, "runtime_config": runtime_config}


def get_market_insight_runtime_config() -> dict[str, Any]:
    return get_market_insight_config()["runtime_config"]


def set_market_insight_runtime_config(runtime_config: dict[str, Any]) -> dict[str, Any]:
    config = get_market_insight_config()
    merged_runtime_config = _sanitize_runtime_config(runtime_config)
    persisted = {
        "excel_path": config["excel_path"],
        "runtime_config": merged_runtime_config,
    }
    CONFIG_FILE.write_text(
        json.dumps(_json_safe(persisted), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return merged_runtime_config


def _get_forecast_version_rows() -> list[dict[str, Any]]:
    """从 SQLite 加载 forecast_versions，按 created_at 倒序"""
    try:
        from backend.db.engine import get_sync_session
        from backend.db.models.market_insight import MarketInsightForecastVersion

        with get_sync_session() as session:
            rows = (
                session.query(MarketInsightForecastVersion)
                .order_by(MarketInsightForecastVersion.created_at.desc())
                .all()
            )
            return [
                {
                    "version_id": row.version_id,
                    "version_label": row.version_label or "",
                    "target_month": row.target_month or "",
                    "model_name": row.model_name or "",
                    "model_mode": row.model_mode or "auto",
                    "data_cutoff_date": row.data_cutoff_date or "",
                    "point_forecast": row.point_forecast or 0.0,
                    "lower_bound": row.lower_bound,
                    "upper_bound": row.upper_bound,
                    "confidence_level": row.confidence_level or 0.9,
                    "backtest_mape": row.backtest_mape,
                    "sample_size": row.sample_size,
                    "is_autoregressive": bool(row.is_autoregressive),
                    "adopted": bool(row.adopted),
                    "note": row.note or "",
                    "extra": json.loads(row.extra_json or "{}"),
                    "created_at": row.created_at,
                    "updated_at": row.updated_at,
                }
                for row in rows
            ]
    except Exception as _exc:
        logger.exception("Suppressed error in config")
        return []


def _migrate_json_to_sqlite() -> None:
    """一次性迁移：JSON → SQLite（幂等）"""
    if not FORECAST_VERSION_FILE.exists():
        return
    try:
        content = FORECAST_VERSION_FILE.read_text(encoding="utf-8")
        if not content.strip():
            return
        rows = json.loads(content)
        if not isinstance(rows, list) or not rows:
            return
    except Exception as _exc:
        logger.exception("Suppressed error in config")
        return

    # 检查是否已迁移（SQLite 有数据则跳过）
    existing = _get_forecast_version_rows()
    if existing:
        return  # 已迁移

    try:
        from backend.db.engine import get_sync_session
        from backend.db.models.market_insight import MarketInsightForecastVersion

        with get_sync_session() as session:
            for row in rows:
                extra = {
                    k: v
                    for k, v in row.items()
                    if k
                    not in (
                        "version_id",
                        "version_label",
                        "target_month",
                        "model_name",
                        "model_mode",
                        "data_cutoff_date",
                        "point_forecast",
                        "lower_bound",
                        "upper_bound",
                        "confidence_level",
                        "backtest_mape",
                        "sample_size",
                        "is_autoregressive",
                        "adopted",
                        "note",
                        "created_at",
                        "updated_at",
                    )
                }
                session.add(
                    MarketInsightForecastVersion(
                        version_id=str(row.get("version_id", "")),
                        version_label=str(row.get("version_label", "")),
                        target_month=str(row.get("target_month", "")),
                        model_name=str(row.get("model_name", "")),
                        model_mode=str(row.get("model_mode", "auto")),
                        data_cutoff_date=str(row.get("data_cutoff_date", "")),
                        point_forecast=float(row.get("point_forecast", 0.0)),
                        lower_bound=float(row["lower_bound"]) if row.get("lower_bound") is not None else None,
                        upper_bound=float(row["upper_bound"]) if row.get("upper_bound") is not None else None,
                        confidence_level=float(row.get("confidence_level", 0.9)),
                        backtest_mape=float(row["backtest_mape"]) if row.get("backtest_mape") is not None else None,
                        sample_size=int(row["sample_size"]) if row.get("sample_size") is not None else None,
                        is_autoregressive=1 if row.get("is_autoregressive") else 0,
                        adopted=1 if row.get("adopted", True) else 0,
                        note=str(row.get("note", "")),
                        extra_json=json.dumps(extra),
                        created_at=str(row.get("created_at", "")),
                        updated_at=str(row.get("updated_at") or ""),
                    )
                )
        # 迁移成功后备份 JSON
        backup = FORECAST_VERSION_FILE.with_suffix(".json.bak")
        FORECAST_VERSION_FILE.rename(backup)
    except Exception as _exc:
        logger.exception("Suppressed error in config")
        pass  # 迁移失败不影响正常运行（下次启动再试）


def load_forecast_versions() -> list[dict[str, Any]]:
    """加载预测版本（SQLite 优先，自动迁移 JSON）"""
    _migrate_json_to_sqlite()
    return _get_forecast_version_rows()


def save_forecast_versions(rows: list[dict[str, Any]]) -> None:
    """保留接口：批量写入 SQLite（幂等）"""
    try:
        from backend.db.engine import get_sync_session
        from backend.db.models.market_insight import MarketInsightForecastVersion

        with get_sync_session() as session:
            for row in rows:
                version_id = str(row.get("version_id") or "")
                if not version_id:
                    continue
                existing = session.query(MarketInsightForecastVersion).filter_by(version_id=version_id).first()
                if existing:
                    continue
                extra = {
                    k: v
                    for k, v in row.items()
                    if k
                    not in (
                        "version_id",
                        "version_label",
                        "target_month",
                        "model_name",
                        "model_mode",
                        "data_cutoff_date",
                        "point_forecast",
                        "lower_bound",
                        "upper_bound",
                        "confidence_level",
                        "backtest_mape",
                        "sample_size",
                        "is_autoregressive",
                        "adopted",
                        "note",
                        "created_at",
                        "updated_at",
                    )
                }
                session.add(
                    MarketInsightForecastVersion(
                        version_id=version_id,
                        version_label=str(row.get("version_label", "")),
                        target_month=str(row.get("target_month", "")),
                        model_name=str(row.get("model_name", "")),
                        model_mode=str(row.get("model_mode", "auto")),
                        data_cutoff_date=str(row.get("data_cutoff_date", "")),
                        point_forecast=float(row.get("point_forecast", 0.0)),
                        lower_bound=float(row["lower_bound"]) if row.get("lower_bound") is not None else None,
                        upper_bound=float(row["upper_bound"]) if row.get("upper_bound") is not None else None,
                        confidence_level=float(row.get("confidence_level", 0.9)),
                        backtest_mape=float(row["backtest_mape"]) if row.get("backtest_mape") is not None else None,
                        sample_size=int(row["sample_size"]) if row.get("sample_size") is not None else None,
                        is_autoregressive=1 if row.get("is_autoregressive") else 0,
                        adopted=1 if row.get("adopted", True) else 0,
                        note=str(row.get("note", "")),
                        extra_json=json.dumps(extra),
                        created_at=str(row.get("created_at", "")),
                        updated_at=str(row.get("updated_at") or ""),
                    )
                )
    except Exception as _exc:
        logger.exception("Suppressed error in config")
        pass  # SQLite 不可用时静默忽略


def save_market_insight_forecast_version(version: dict[str, Any]) -> dict[str, Any]:
    """保存/更新单个预测版本（upsert）"""
    version_id = str(version.get("version_id") or "").strip()
    if not version_id:
        raise ValueError("version_id 不能为空")
    runtime_config = get_market_insight_runtime_config()
    retention_limit = int(
        runtime_config.get("version_retention_limit") or DEFAULT_RUNTIME_CONFIG["version_retention_limit"]
    )

    try:
        from backend.db.engine import get_sync_session
        from backend.db.models.market_insight import MarketInsightForecastVersion

        with get_sync_session() as session:
            # 软删除旧版本（mark adopted=False）
            session.query(MarketInsightForecastVersion).filter_by(version_id=version_id).update({"adopted": 0})
            # 插入新版本
            extra = {
                k: v
                for k, v in version.items()
                if k
                not in (
                    "version_id",
                    "version_label",
                    "target_month",
                    "model_name",
                    "model_mode",
                    "data_cutoff_date",
                    "point_forecast",
                    "lower_bound",
                    "upper_bound",
                    "confidence_level",
                    "backtest_mape",
                    "sample_size",
                    "is_autoregressive",
                    "adopted",
                    "note",
                    "created_at",
                    "updated_at",
                )
            }
            new_row = MarketInsightForecastVersion(
                version_id=version_id,
                version_label=str(version.get("version_label", "")),
                target_month=str(version.get("target_month", "")),
                model_name=str(version.get("model_name", "")),
                model_mode=str(version.get("model_mode", "auto")),
                data_cutoff_date=str(version.get("data_cutoff_date", "")),
                point_forecast=float(version.get("point_forecast", 0.0)),
                lower_bound=float(version["lower_bound"]) if version.get("lower_bound") is not None else None,
                upper_bound=float(version["upper_bound"]) if version.get("upper_bound") is not None else None,
                confidence_level=float(version.get("confidence_level", 0.9)),
                backtest_mape=float(version["backtest_mape"]) if version.get("backtest_mape") is not None else None,
                sample_size=int(version["sample_size"]) if version.get("sample_size") is not None else None,
                is_autoregressive=1 if version.get("is_autoregressive") else 0,
                adopted=1,
                note=str(version.get("note", "")),
                extra_json=json.dumps(extra),
                created_at=str(version.get("created_at", "")),
                updated_at=None,
            )
            session.add(new_row)
            # 保留最新 N 条
            all_rows = (
                session.query(MarketInsightForecastVersion)
                .order_by(MarketInsightForecastVersion.created_at.desc())
                .all()
            )
            if len(all_rows) > retention_limit:
                for old_row in all_rows[retention_limit:]:
                    session.delete(old_row)
        saved_version = _json_safe({**version, "adopted": True})
    except Exception as _exc:
        # SQLite 不可用时 fallback 到内存
        logger.exception("Suppressed error in config")
        saved_version = {**version, "adopted": True}

    versions = load_forecast_versions()
    return {"saved_version": saved_version, "versions": versions[:retention_limit]}


def delete_market_insight_forecast_version(version_id: str) -> dict[str, Any]:
    """删除预测版本"""
    normalized_version_id = str(version_id or "").strip()
    if not normalized_version_id:
        raise ValueError("version_id 不能为空")
    try:
        from backend.db.engine import get_sync_session
        from backend.db.models.market_insight import MarketInsightForecastVersion

        with get_sync_session() as session:
            count = session.query(MarketInsightForecastVersion).filter_by(version_id=normalized_version_id).delete()
            if count == 0:
                raise ValueError("未找到要删除的预测版本")
        versions = load_forecast_versions()
        return {
            "deleted_version_id": normalized_version_id,
            "versions": versions,
            "draft_version": versions[0] if versions else None,
        }
    except ValueError:
        raise
    except Exception as _exc:
        # SQLite 不可用时 fallback
        logger.exception("Suppressed error in config")
        versions = load_forecast_versions()
        retained = [v for v in versions if str(v.get("version_id")) != normalized_version_id]
        if len(retained) == len(versions):
            raise ValueError("未找到要删除的预测版本") from None
        return {
            "deleted_version_id": normalized_version_id,
            "versions": retained,
            "draft_version": retained[0] if retained else None,
        }


def get_market_insight_source_config() -> dict[str, str | list]:
    config = get_market_insight_config()
    runtime_config = config.get("runtime_config", {})
    return {
        "data_source_mode": config.get("data_source_mode", "preset"),
        "excel_path": config["excel_path"],
        "target_col": config.get("target_col") or runtime_config.get("target_col", "total_import"),
        "target_label": config.get("target_label") or runtime_config.get("target_label", "总计"),
        "selected_feature_columns": config.get("selected_feature_columns", []),
    }


def set_market_insight_source_config(
    excel_path: str,
    target_col: str = "total_import",
    target_label: str = "总计",
    data_source_mode: str = "custom",
    selected_feature_columns: list[str] | None = None,
) -> dict[str, str | list]:
    normalized = str(excel_path or "").strip()
    if not normalized:
        raise ValueError("数据源路径不能为空")
    config = get_market_insight_config()
    persisted = {
        "data_source_mode": data_source_mode,
        "excel_path": normalized,
        "target_col": target_col,
        "target_label": target_label,
        "selected_feature_columns": selected_feature_columns or [],
        "runtime_config": config["runtime_config"],
    }
    CONFIG_FILE.write_text(
        json.dumps(_json_safe(persisted), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return {
        "excel_path": normalized,
        "target_col": target_col,
        "target_label": target_label,
        "data_source_mode": data_source_mode,
        "selected_feature_columns": selected_feature_columns or [],
    }


def update_market_insight_target_config(
    target_col: str,
    target_label: str,
    data_source_mode: str = "preset",
    selected_feature_columns: list[str] | None = None,
) -> dict[str, str | list]:
    """仅更新 target_col / target_label / selected_feature_columns，保留其他配置。"""
    config = get_market_insight_config()
    persisted = {
        "data_source_mode": data_source_mode or config.get("data_source_mode", "preset"),
        "excel_path": config["excel_path"],
        "target_col": target_col,
        "target_label": target_label,
        "selected_feature_columns": selected_feature_columns or [],
        "runtime_config": config["runtime_config"],
    }
    CONFIG_FILE.write_text(
        json.dumps(_json_safe(persisted), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return {
        "data_source_mode": persisted["data_source_mode"],
        "excel_path": persisted["excel_path"],
        "target_col": target_col,
        "target_label": target_label,
        "selected_feature_columns": selected_feature_columns or [],
    }


def get_market_insight_excel_path():
    from pathlib import Path

    config = get_market_insight_source_config()
    return Path(config["excel_path"])
