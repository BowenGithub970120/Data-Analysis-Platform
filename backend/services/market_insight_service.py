"""
行情分析预测服务（兼容门面）

说明：
- 真实实现位于 `backend.services.market_insight` 包的各子模块
- 本文件保留原导入路径，避免影响既有调用方
"""

from __future__ import annotations

from typing import Any

from .market_insight import *  # noqa: F401, F403
from .market_insight import (  # noqa: F401
    _json_safe,
    _parse_huiyi_field,
    _parse_mofcom_field,
    _read_history_table_from_sqlite,
    analyze_excel_structure,
    calculate_market_insight,
    delete_market_insight_forecast_version,
    get_market_insight_history_table,
    get_market_insight_runtime_config,
    get_market_insight_source_config,
    get_market_insight_source_config_public,
    save_market_insight_forecast_version,
    set_market_insight_runtime_config,
    sync_market_insight_excel_to_sqlite,
)
from .market_insight.available_columns import get_available_target_columns, get_feature_column_schema
from .market_insight.config import update_market_insight_target_config
from .market_insight.training_feature_plan import get_training_feature_plan

# ── Service 层（FastAPI Depends 注入）────────────────────────────────────
from .market_insight_factor_service import (
    calculate_factor_analysis,
    diagnose_factor_data,
    get_available_indicators,
)


class MarketInsightService:
    """行情分析业务逻辑编排层（薄外观）。"""

    # ── Excel 结构分析 ──────────────────────────────────────────────────────

    def analyze_excel_structure(self, excel_path: str, sheet_name: str) -> dict:
        return analyze_excel_structure(excel_path, sheet_name)

    def sync_excel_to_sqlite(self, temp_path: str) -> dict:
        return sync_market_insight_excel_to_sqlite(temp_path)

    # ── 历史数据表 ──────────────────────────────────────────────────────

    def get_history_table(
        self,
        sheet_name: str | None = None,
        page: int = 1,
        page_size: int = 20,
        keyword: str | None = None,
        filters: dict | None = None,
        sort_by: str | None = None,
        sort_order: str = "desc",
    ) -> dict:
        return get_market_insight_history_table(
            sheet_name=sheet_name,
            page=page,
            page_size=page_size,
            keyword=keyword,
            filters=filters,
            sort_by=sort_by,
            sort_order=sort_order,
        )

    # ── 预测版本管理 ────────────────────────────────────────────────────

    def save_forecast_version(self, version: dict) -> dict:
        return save_market_insight_forecast_version(version)

    def delete_forecast_version(self, version_id: str) -> dict:
        return delete_market_insight_forecast_version(version_id)

    # ── 运行配置 ──────────────────────────────────────────────────────

    def get_runtime_config(self) -> dict:
        return get_market_insight_runtime_config()

    def set_runtime_config(self, config: dict) -> dict:
        return set_market_insight_runtime_config(config)

    def get_source_config(self) -> dict:
        return get_market_insight_source_config()

    def get_source_config_public(self) -> dict:
        return get_market_insight_source_config_public()

    def update_target_config(
        self,
        target_col: str,
        target_label: str,
        data_source_mode: str = "preset",
        selected_feature_columns: list[str] | None = None,
    ) -> dict:
        return update_market_insight_target_config(
            target_col=target_col,
            target_label=target_label,
            data_source_mode=data_source_mode,
            selected_feature_columns=selected_feature_columns,
        )

    def get_available_columns(self) -> list[dict]:
        return get_available_target_columns()

    def get_feature_column_schema(self) -> dict:
        return get_feature_column_schema()

    def get_training_feature_plan(self) -> dict:
        return get_training_feature_plan()

    # ── 行情计算 ──────────────────────────────────────────────────────

    def calculate(
        self,
        horizon: int = 1,
        model_mode: str = "auto",
        history_window: int = 18,
        target_month: str | None = None,
        backcast_targets: list[str] | None = None,
        seasonal_period: int = 12,
        seasonal_model: str = "additive",
        model_params: dict[str, Any] | None = None,
        enabled_models: list[str] | None = None,
        country_models: dict[str, Any] | None = None,
        progress_callback=None,
    ) -> dict:
        return calculate_market_insight(
            horizon=horizon,
            model_mode=model_mode,
            history_window=history_window,
            target_month=target_month,
            backcast_targets=backcast_targets,
            seasonal_period=seasonal_period,
            seasonal_model=seasonal_model,
            model_params=model_params,
            enabled_models=enabled_models,
            country_models=country_models,
            progress_callback=progress_callback,
        )

    # ── 因子分析（delegates to market_insight_factor_service）───

    def get_available_indicators(self) -> list:
        return get_available_indicators()

    def calculate_factor_analysis(
        self,
        method: str = "pca",
        variables: list[str] | None = None,
        n_components: int | None = None,
        history_window: int = 36,
    ) -> dict:
        return calculate_factor_analysis(
            method=method,
            variables=variables,
            n_components=n_components,
            history_window=history_window,
        )

    def diagnose_factor_data(
        self,
        variables: list[str],
        history_window: int = 36,
    ) -> dict:
        return diagnose_factor_data(
            columns=variables,
            history_window=history_window,
        )

    def get_model_results(self) -> dict[str, dict]:
        """从 model_performance_log 读取每模型最新训练结果（英文字段 key）。"""
        import sqlite3

        from backend.services.market_insight.constants import MARKET_INSIGHT_DB_FILE

        label_to_key = {
            "到港滞后回归": "arrive_regression",
            "ARIMA": "arima",
            "ARIMAX": "arimax",
            "异常检测": "anomaly_detection",
            "自回归": "autoregressive",
            "特征工程回归": "feature_regression",
            "混合集成": "hybrid_ensemble",
            "残差修正回归": "residual_corrected_regression",
            "滚动均值": "rolling_mean",
            "SARIMA": "sarima",
            "SARIMAX": "sarimax",
            "季节性朴素": "seasonal_naive",
            "季节趋势回归": "seasonal_trend",
            "Sktime桥接": "sktime_bridge",
            "XGBoost 回归": "xgboost_regression",
        }

        with sqlite3.connect(str(MARKET_INSIGHT_DB_FILE)) as conn:
            rows = conn.execute(
                """SELECT m.model_key, m.backtest_mape, m.backtest_rmse,
                          m.data_points, m.run_at
                   FROM model_performance_log m
                   INNER JOIN (
                       SELECT model_key, MAX(id) AS max_id
                       FROM model_performance_log
                       GROUP BY model_key
                   ) latest ON m.id = latest.max_id
                   ORDER BY m.backtest_mape"""
            ).fetchall()

        results: dict[str, dict] = {}
        for r in rows:
            label = r[0]
            en_key = label_to_key.get(label, label)
            results[en_key] = {
                "model_name": label,
                "backtest_mape": round(r[1], 6) if r[1] is not None else None,
                "backtest_rmse": round(r[2], 2) if r[2] is not None else None,
                "data_points": r[3],
                "last_run": r[4][:19] if r[4] else None,
            }
        return results

    def get_training_progress(self, since_id: int = 0) -> dict:
        """返回训练进度：since_id 之后的新记录数和模型列表。"""
        import sqlite3

        from backend.services.market_insight.constants import MARKET_INSIGHT_DB_FILE

        with sqlite3.connect(str(MARKET_INSIGHT_DB_FILE)) as conn:
            cur_max = conn.execute("SELECT MAX(id) FROM model_performance_log").fetchone()[0] or 0
            new_cnt = conn.execute("SELECT COUNT(*) FROM model_performance_log WHERE id > ?", (since_id,)).fetchone()[0]
            recent = conn.execute(
                "SELECT DISTINCT model_key FROM model_performance_log WHERE id > ?", (since_id,)
            ).fetchall()
            # 注册表中的全部模型数
            from .market_insight.registry import insight_registry

            total_registered = len(insight_registry.get_name_map())
        return {
            "max_id": cur_max,
            "since_id": since_id,
            "new_records": new_cnt,
            "recent_models": [r[0] for r in recent],
            "total_registered": total_registered,
        }


# ── FastAPI 依赖注入 ──────────────────────────────────────────────────────

_service: MarketInsightService | None = None


def get_market_insight_service() -> MarketInsightService:
    """MarketInsightService 单例（用于 FastAPI 依赖注入）。"""
    global _service
    if _service is None:
        _service = MarketInsightService()
    return _service
