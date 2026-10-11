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


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 预测版本仓储（领域接口 + 延迟注入基础设施实现）
#
# 遵循 DDD 依赖倒置原则：
# - 领域层定义 ForecastVersionRepository 接口
# - 基础设施层（SqliteForecastVersionRepository）提供具体实现
# - 此处通过延迟 import 注入默认实现，避免模块级反向依赖
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_forecast_version_repo: Any = None  # 延迟初始化


def _get_forecast_repo():
    """获取预测版本仓储实例（延迟初始化）。

    首次调用时从 infrastructure 层导入默认实现并构造实例。
    领域层不直接依赖基础设施类型，仅通过 ForecastVersionRepository 接口交互。
    """
    global _forecast_version_repo
    if _forecast_version_repo is None:
        from backend.src.apps.market_insight.infrastructure.repositories.forecast_version_repository import (
            SqliteForecastVersionRepository,
        )

        _forecast_version_repo = SqliteForecastVersionRepository(
            forecast_version_file=FORECAST_VERSION_FILE,
            default_runtime_config=DEFAULT_RUNTIME_CONFIG,
        )
    return _forecast_version_repo


def load_forecast_versions() -> list[dict[str, Any]]:
    """加载预测版本（SQLite 优先，自动迁移 JSON）

    通过 ForecastVersionRepository 接口调用，领域层不依赖具体 DB 实现。
    """
    return _get_forecast_repo().load_all()


def save_forecast_versions(rows: list[dict[str, Any]]) -> None:
    """保留接口：批量写入 SQLite（幂等）

    通过 ForecastVersionRepository 接口调用。
    """
    _get_forecast_repo().save_all(rows)


def save_market_insight_forecast_version(version: dict[str, Any]) -> dict[str, Any]:
    """保存/更新单个预测版本（upsert）

    通过 ForecastVersionRepository 接口调用，领域层不依赖具体 DB 实现。
    """
    return _get_forecast_repo().upsert(version)


def delete_market_insight_forecast_version(version_id: str) -> dict[str, Any]:
    """删除预测版本

    通过 ForecastVersionRepository 接口调用，领域层不依赖具体 DB 实现。
    """
    return _get_forecast_repo().delete(version_id)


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
) -> dict[str, str | list]:
    """仅更新 target_col / target_label，保留其他配置。"""
    config = get_market_insight_config()
    persisted = {
        "data_source_mode": config.get("data_source_mode", "preset"),
        "excel_path": config["excel_path"],
        "target_col": target_col,
        "target_label": target_label,
        "selected_feature_columns": config.get("selected_feature_columns", []),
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
        "selected_feature_columns": config.get("selected_feature_columns", []),
    }


def get_market_insight_excel_path():
    from pathlib import Path

    config = get_market_insight_source_config()
    return Path(config["excel_path"])
